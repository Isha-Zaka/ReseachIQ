from langchain_tavily import TavilySearch, TavilyExtract


def get_research_tools():
    web_search = TavilySearch(
        max_results=5,
        search_depth="basic",
        include_answer=False,
        include_raw_content=False,
    )
    extract_content = TavilyExtract(
        extract_depth="basic",
        include_images=False,
    )
    return [web_search, extract_content]
