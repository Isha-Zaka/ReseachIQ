from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ResearchTask(BaseModel):
    title: str = Field(description="Short research task title")
    objective: str = Field(description="Specific research objective")
    questions: list[str] = Field(
        min_length=1,
        description="Questions the researcher must answer",
    )


class ResearchPlan(BaseModel):
    tasks: list[ResearchTask] = Field(
        min_length=1,
        max_length=5,
        description="Independent tasks covering the research objective",
    )


class WorkerFinding(BaseModel):
    task_id: int
    task_title: str
    report: str


class VerificationResult(BaseModel):
    verdict: Literal["ready", "needs_research", "incomplete"]
    evidence_notes: str = Field(
        description="Checks performed, source URLs, corrections and remaining uncertainty"
    )
    gaps: list[str] = Field(description="Material unresolved research gaps")
    follow_up_tasks: list[ResearchTask] = Field(
        max_length=3,
        description="Targeted, independent tasks for resolving the gaps",
    )

    @model_validator(mode="after")
    def check_verdict(self):
        if self.verdict == "ready" and (self.gaps or self.follow_up_tasks):
            raise ValueError("Ready requires no material gaps or follow-up tasks.")
        if self.verdict == "needs_research" and not (self.gaps and self.follow_up_tasks):
            raise ValueError("Needs research requires gaps and follow-up tasks.")
        if self.verdict == "incomplete" and (not self.gaps or self.follow_up_tasks):
            raise ValueError("Incomplete requires gaps and no actionable follow-up tasks.")
        return self
