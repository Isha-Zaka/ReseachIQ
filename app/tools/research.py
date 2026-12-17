import os
from threading import Lock
from langchain.tools import tool
from tavily import TavilyClient
from app.evidence import EvidenceRegistry


def get_research_tools(registry: EvidenceRegistry):
    # A client and registry are scoped to one agent run. Serialize access
    # to this client if LangChain calls multiple tools concurrently.
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    client_lock = Lock()

    def capture(rows, kind, text_key):
        records = []
        for row in rows:
            try:
                record = registry.add(row['url'], row.get('title') or '',
                                      row.get(text_key) or '', kind)
                records.append(record.model_dump())
            except (KeyError, ValueError):
                continue
        return records

    @tool
    def web_search(query: str) -> dict:
        """Search public web sources. Returns registered evidence IDs and search excerpts."""
        with client_lock:
            result = client.search(query=query, max_results=5, search_depth="basic",
                                   include_answer=False, include_raw_content=False)
        return {"evidence": capture(result.get('results', []), 'search', 'content')}

    @tool
    def extract_content(urls: list[str]) -> dict:
        """Read up to three previously discovered public URLs. Returns registered evidence IDs and extracted text."""
        allowed = []
        for url in urls[:3]:
            try:
                if registry.knows(url):
                    allowed.append(url)
            except ValueError:
                pass
        if not allowed:
            return {"evidence": [], "error": "Search for the URLs first."}
        with client_lock:
            result = client.extract(urls=allowed, extract_depth="basic", include_images=False)
        return {"evidence": capture(result.get('results', []), 'extract', 'raw_content'),
                "failed_count": len(result.get('failed_results', []))}

    return [web_search, extract_content]
