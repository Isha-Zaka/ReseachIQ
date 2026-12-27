"""Official MCP v1 SDK bridge for our synchronous CLI graph."""
import asyncio
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from app.tools.mcp_policy import ALLOWED


class ScholarlyClient:
    def __init__(self, url: str = ''):
        self.url = url
        if url:
            parts = urlsplit(url)
            if (parts.scheme != 'https' and not (parts.scheme == 'http' and parts.hostname in {'localhost', '127.0.0.1'})) or not parts.hostname or parts.username or parts.password:
                raise ValueError('Use a trusted HTTPS MCP endpoint or local HTTP endpoint')

    @asynccontextmanager
    async def session(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from mcp.client.streamable_http import streamablehttp_client
        if self.url:
            async with streamablehttp_client(self.url, timeout=15, sse_read_timeout=30) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session
        else:
            # Do not forward Google/Tavily credentials to the child process.
            env = {k: os.environ[k] for k in ('PATH', 'HOME', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'CROSSREF_MAILTO') if k in os.environ}
            params = StdioServerParameters(command=sys.executable,
                args=['-m', 'mcp_servers.scholarly'],
                cwd=str(Path(__file__).resolve().parents[2]), env=env)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session

    async def _discover(self):
        async with self.session() as session:
            result = await session.list_tools()
            # Our controlled server has two tools, on its first page.
            # Reject unexpected argument contracts even for allowed names.
            return {t.name for t in result.tools if t.name in ALLOWED
                    and t.inputSchema.get('properties', {}).get(ALLOWED[t.name], {}).get('type') == 'string'
                    and set(t.inputSchema.get('required', [])) == {ALLOWED[t.name]}}

    def discover(self):
        return asyncio.run(asyncio.wait_for(self._discover(), timeout=30))

    async def _call(self, name, arguments):
        async with self.session() as session:
            result = await session.call_tool(name, arguments=arguments)
            if result.isError or not isinstance(result.structuredContent, dict):
                raise ValueError('MCP tool did not return a successful structured result')
            return result.structuredContent

    def call(self, name: str, arguments: dict):
        if name not in ALLOWED or set(arguments) != {ALLOWED[name]}:
            raise ValueError('Tool or argument not permitted')
        value = arguments[ALLOWED[name]]
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 500:
            raise ValueError('Invalid tool argument')
        return asyncio.run(asyncio.wait_for(self._call(name, arguments), timeout=35))
