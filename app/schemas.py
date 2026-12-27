from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ResearchTask(BaseModel):
    source_scope: Literal["web", "scholarly"] = Field(default="web", description="Use scholarly for tasks needing publication metadata; otherwise web")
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


class Evidence(BaseModel):
    evidence_id: str
    source_id: str
    url: str
    title: str
    text: str
    kind: Literal["search", "extract", "metadata"]
    retrieved_at: str
    collector: str
    truncated: bool = False


class EvidenceReference(BaseModel):
    evidence_id: str
    quote: str = Field(min_length=10, max_length=500)


class ClaimDraft(BaseModel):
    statement: str = Field(min_length=1, max_length=1000)
    references: list[EvidenceReference] = Field(min_length=1, max_length=5)


class WorkerOutput(BaseModel):
    claims: list[ClaimDraft] = Field(max_length=12)
    unanswered_questions: list[str]


class Claim(ClaimDraft):
    claim_id: str
    task_id: int


class WorkerFinding(BaseModel):
    task_id: int
    task_title: str
    claims: list[Claim]
    evidence: list[Evidence]
    issues: list[str]


class ReportOutline(BaseModel):
    summary_claim_ids: list[str] = Field(max_length=5)
    ordered_claim_ids: list[str]


class VerificationResult(BaseModel):
    verdict: Literal["ready", "needs_research", "incomplete"]
    approved_claim_ids: list[str] = Field(description="Only claim IDs supported by the evidence and review")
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
