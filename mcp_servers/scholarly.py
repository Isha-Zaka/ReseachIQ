"""MCP server with two read-only tools backed by the live Crossref REST API."""
import os
import httpx
from mcp.server.fastmcp import FastMCP
from mcp_servers.crossref_data import BASE_URL, record_url, normalize_record

mcp = FastMCP('scholarly-research', host='127.0.0.1', port=8001)


def request(url: str, params=None):
    params = dict(params or {})
    email = os.getenv('CROSSREF_MAILTO')
    if email:
        params['mailto'] = email
    agent = 'ResearchIQ/0.7' + (f' (mailto:{email})' if email else '')
    with httpx.Client(timeout=12, follow_redirects=False) as client:
        response = client.get(url, params=params, headers={'User-Agent': agent})
        response.raise_for_status()
        return response.json()['message']


@mcp.tool()
def search_publications(query: str) -> dict:
    """Find scholarly publication metadata (not full text) using Crossref."""
    query = query.strip()
    if not 1 <= len(query) <= 500:
        raise ValueError('Query must be 1–500 characters')
    message = request(BASE_URL, {'query.bibliographic': query, 'rows': 5})
    records = []
    for item in message.get('items', [])[:5]:
        try:
            records.append(normalize_record(item))
        except (KeyError, ValueError, TypeError, IndexError):
            continue
    return {'records': records}


@mcp.tool()
def lookup_publication(doi: str) -> dict:
    """Retrieve a Crossref metadata record for a specific DOI, not full text."""
    return {'records': [normalize_record(request(record_url(doi)))]}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--http', action='store_true')
    args = parser.parse_args()
    mcp.run(transport='streamable-http' if args.http else 'stdio')
