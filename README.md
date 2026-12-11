# ResearchIQ 

Explicit LangGraph planning workflow followed by one LangChain research agent. All research tasks execute in a single agent context.

## Run locally (Python 3.11+)

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell activate with `.venv\Scripts\Activate.ps1` and copy with `Copy-Item .env.example .env`.

Fill in `GOOGLE_API_KEY` (https://aistudio.google.com/apikey) and `TAVILY_API_KEY` (https://app.tavily.com/). Confirm the configured Gemini model is available for your API project and check quotas/pricing before running.

```bash
python main.py
```

Example query: Compare AWS, Azure and Google Cloud for enterprise AI agent development, including deployment, security, observability and pricing. Use official sources and citations.

## Scope and limitations

Single research agent, no frontend, database, AWS deployment or independent citation validation. Recursion limit controls graph steps, not exact tool calls or cost. Retrieved web content is untrusted; prompt instructions are not a complete security boundary. Dependency ranges are not a tested lockfile. Python syntax was checked, but live model/tool calls were not tested.

## Documentation

- https://docs.langchain.com/oss/python/langchain/agents
- https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai
- https://docs.langchain.com/oss/python/integrations/tools/tavily_search
- https://docs.langchain.com/oss/python/integrations/tools/tavily_extract
- https://docs.langchain.com/oss/python/langgraph/graph-api
