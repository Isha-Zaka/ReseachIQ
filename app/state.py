from typing import TypedDict
from app.schemas import ResearchPlan


class ResearchState(TypedDict, total=False):
    research_query: str
    research_plan: ResearchPlan
    final_report: str
