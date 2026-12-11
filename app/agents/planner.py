from app.models import get_model
from app.schemas import ResearchPlan
from app.prompts import RESEARCH_PLANNER_PROMPT


def create_research_plan(research_query: str) -> ResearchPlan:
    planner = get_model().with_structured_output(
        ResearchPlan,
        method="json_schema",
    )
    plan = planner.invoke([
        {"role": "system", "content": RESEARCH_PLANNER_PROMPT},
        {"role": "user", "content": research_query},
    ])
    if not isinstance(plan, ResearchPlan):
        raise ValueError("Research planner did not return a valid plan.")
    return plan
