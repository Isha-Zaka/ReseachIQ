from pydantic import BaseModel, Field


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
