# ResearchIQ

V5 extends parallel orchestrator-worker graph with an independent tool-calling reviewer and bounded follow-up research. No additional API keys or dependencies beyond V4.

## Run (Python 3.11+)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

Fill `.env` with Google and Tavily credentials and a Gemini model available to your account supporting tool calling and structured output. Never commit `.env`. Example: compare enterprise agent platforms across AWS, Azure and Google Cloud, focusing on deployment, security, and pricing.

## Flow

Planner → Send fan-out → parallel workers → review → either follow-up dispatch (repeat worker phase) or synthesis → END. `round_tasks` is replaced each round; `findings` accumulates via reducer; task IDs are unique across rounds. Verification history is retained. A `ToolStrategy` schema produces a ready, needs_research, or incomplete verdict. The graph, not the LLM, enforces two additional rounds and three tasks per follow-up (11 research worker runs maximum for a five-task initial plan, excluding verification runs). A partial report is explicitly labeled and includes the latest unresolved gaps if the budget is exhausted or no actionable follow-up remains.

## Tests

```bash
python -m unittest discover -s tests -v
```

Mocked tests cover parallel execution, one successful follow-up, exhausted round budget, incomplete verdict, and inconsistent schema. No API credentials required for mocks, but install dependencies first.

## Limitations

The reviewer performs independent searches/extractions but is itself an LLM, so a reviewed report is not a guarantee of accuracy. Citations and raw source evidence are not yet stored and validated programmatically. The round cap is not a hard time, token, tool-call or cost budget; graph recursion limits are separate. Unhandled worker or verifier errors still fail the run. No database, frontend or persistent checkpointing yet. The code was syntax checked; dependency integration and live API execution have not been verified in the creation environment.
