"""Application-owned allowlist; discovery is not authorization."""
ALLOWED = {'search_publications': 'query', 'lookup_publication': 'doi'}


def allowed_tools(discovered, source_scope: str, enabled: bool):
    if not enabled or source_scope != 'scholarly':
        return set()
    return set(discovered) & ALLOWED.keys()
