"""Expose only approved MCP tools, and register their returned evidence."""
import os
from langchain.tools import tool
from app.tools.mcp_client import ScholarlyClient
from app.tools.mcp_policy import allowed_tools
from app.tools.mcp_evidence import capture_publications


def get_mcp_tools(registry, source_scope: str):
    if source_scope != 'scholarly':
        return []
    enabled = os.getenv('MCP_ENABLED', 'true').lower() == 'true'
    if not enabled:
        registry.note('Scholarly MCP tools disabled by application configuration.')
        return []
    try:
        client = ScholarlyClient(os.getenv('MCP_SERVER_URL', ''))
        allowed = allowed_tools(client.discover(), source_scope, enabled)
    except Exception as exc:
        registry.note(f'Scholarly MCP discovery failed ({type(exc).__name__}); web tools remain available.')
        return []
    if len(allowed) != 2:
        registry.note('One or more expected scholarly MCP tools were unavailable or incompatible.')

    def execute(name, args):
        if name not in allowed:
            return {'evidence': [], 'error': 'Tool not permitted.'}
        try:
            return capture_publications(client.call(name, args), registry)
        except Exception as exc:
            registry.note(f'{name} failed ({type(exc).__name__}).')
            return {'evidence': [], 'error': 'Scholarly source unavailable or invalid; use other sources or report the gap.'}

    @tool
    def search_publications(query: str) -> dict:
        """Search Crossref scholarly publication metadata. Does not retrieve paper findings or full text."""
        return execute('search_publications', {'query': query})

    @tool
    def lookup_publication(doi: str) -> dict:
        """Look up publication title, DOI, year and venue in Crossref. Metadata only."""
        return execute('lookup_publication', {'doi': doi})

    return [t for t in (search_publications, lookup_publication) if t.name in allowed]
