import operator
from typing import Annotated, TypedDict

from app.schemas import ResearchPlan, ResearchTask, WorkerFinding


class ResearchState(TypedDict, total=False):
    research_query: str
    research_plan: ResearchPlan
    findings: Annotated[list[WorkerFinding], operator.add]
    final_report: str


class WorkerState(TypedDict):
    research_query: str
    task_id: int
    task: ResearchTask
