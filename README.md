# ResearchIQ V7 — Evidence-backed multi-agent research

V6 extends V5's dynamic parallel research and bounded verification loop. Python captures tool-returned source text before a worker creates claims. Workers return evidence IDs and verbatim quotes; the application rejects unknown IDs and quotes absent from the collected text. The reviewer returns approved claim IDs and may delegate follow-up research. The final model orders existing claims, and Python renders citations and sources from the registry.

## Setup (Python 3.11+)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
Set `GOOGLE_API_KEY`, `TAVILY_API_KEY` and a Gemini `MODEL_NAME` that supports tool calling and structured output. Run `python main.py`. Example: Compare enterprise agent deployment options across AWS, Azure and Google Cloud using official sources.

Each completed run writes `outputs/<run-id>/report.md` and `evidence.json` with worker and reviewer retrieval records, claim references, and review decisions. This is local output, not database persistence or resumable execution. Do not commit private research or API keys.

## Tests

```bash
python -m unittest discover -s tests -p 'test_evidence.py' -v
python -m unittest discover -s tests -v
```
The first command checks pure Python evidence logic with Pydantic. The full suite also uses LangGraph and mocked agents. No API calls are made by tests.

## Limitations

- Exact quote presence and known evidence IDs do not guarantee semantic support, independent sources, freshness or factual truth. Reviewer judgments are fallible.
- Deduplication is conservative: exact normalized URL and captured content; redirects and mirrored URLs are not resolved. Source excerpts may be capped at 6,000 characters, search excerpts may be provider-selected or summarized, and retrieved timestamps do not imply publication dates.
- Each agent gets its own locked run-local evidence registry. Per-worker and reviewer records preserve collection provenance; merging picks one representative for identical evidence IDs.
- The final report deliberately renders only approved claims, with no free-form factual synthesis. It may be less fluent than a narrative. Unknown outline IDs trigger deterministic ordering. A provider error may still fail the run.
- Extraction accepts only URLs previously returned by search or supplied to the verifier from retrieved evidence; this is not comprehensive URL security or prompt-injection defense.
- Review loops, recursion and parent concurrency are bounded, but not total dollars, wall-clock time or all tool calls. Unexpected errors remain fail-fast. No database, checkpointer, frontend, or deployment yet.

## V7 — Scholarly MCP integration

V7 keeps V6's parallel research, claim validation and report rendering. The
planner now classifies each assignment as `web` or `scholarly`. Scholarly workers
and relevant reviewers get read-only Crossref publication tools, subject to an
application-owned allowlist. Ordinary workers keep Tavily only.

The official MCP Python SDK v1 API is deliberately selected (`mcp>=1.12,<2`)
to preserve a stable API family. The MCP server is a real Crossref-backed service,
not a mocked data source. By default each discovery/call starts a short-lived
stdio child process; this is simple and has subprocess overhead. The child is
not passed the application LLM/search API keys. Optional `CROSSREF_MAILTO` is
used in Crossref requests; public metadata does not require an API key.

- `MCP_ENABLED=true`: enable scholarly tools (default).
- `MCP_SERVER_URL=`: use stdio by default. To use Streamable HTTP locally, run
  `python -m mcp_servers.scholarly --http` in another terminal and set
  `MCP_SERVER_URL=http://127.0.0.1:8001/mcp` in `.env`.
- The HTTP example is loopback-only and unauthenticated. Do not expose it
  publicly. Remote deployments require trusted TLS, authorization and server
  identity/configuration; do not accept an endpoint from a research prompt.
- `CROSSREF_MAILTO=`: optional contact email for Crossref's polite access pool.
  Export it in the server's environment when running the HTTP server separately.
- `MODEL_NAME`: set a Gemini model available to your project supporting tool calls
  and structured output; this is inherited from V6, not live-verified here.

Example research request: `Find scholarly publications on retrieval-augmented
 generation evaluation. Identify their titles, publication years and venues,
 and distinguish bibliographic metadata from substantive research findings.`

The server provides metadata only, not full text. Metadata cannot establish
paper conclusions. The verifier is instructed to reject such unsupported claims.
Tool discovery and calls have timeouts; errors produce notes and web fallback.
There is no guarantee web sources can replace missing scholarly coverage.

Tests: `python -m unittest discover -s tests -v`. Pure evidence and policy tests
require Pydantic only; the protocol discovery test requires MCP and httpx, and the
mocked graph tests require all dependencies. For an actual provider run use
`python main.py` with valid credentials. No test requires Crossref network access.

References:
- https://github.com/modelcontextprotocol/python-sdk
- https://www.crossref.org/documentation/retrieve-metadata/rest-api/
