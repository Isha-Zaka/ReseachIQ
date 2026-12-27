import operator
from typing import Annotated, TypedDict

from app.schemas import ResearchPlan, ResearchTask, WorkerFinding, VerificationResult, Evidence


class ResearchState(TypedDict, total=False):
    research_query: str
    research_plan: ResearchPlan
    round_tasks: list[ResearchTask]
    revision_round: int
    dispatched_count: int
    findings: Annotated[list[WorkerFinding], operator.add]
    verification_history: list[VerificationResult]
    review_evidence: list[Evidence]
    final_report: str
    report_status: str
    scholarly_used: bool


class WorkerState(TypedDict):
    research_query: str
    task_id: int
    task: ResearchTask
