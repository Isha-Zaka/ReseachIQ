import json

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from app.state import ResearchState, WorkerState
from app.schemas import WorkerFinding
from app.config import RECURSION_LIMIT
from app.models import get_model
from app.prompts import REPORT_SYNTHESIS_PROMPT
from app.agents.planner import create_research_plan
from app.agents.researcher import create_research_agent


def planner_node(state: ResearchState):
    plan = create_research_plan(state["research_query"])
    return {"research_plan": plan}


def assign_workers(state: ResearchState) -> list[Send]:
    return [
        Send(
            "worker",
            {
                "research_query": state["research_query"],
                "task_id": task_id,
                "task": task,
            },
        )
        for task_id, task in enumerate(
            state["research_plan"].tasks, start=1
        )
    ]


def worker_node(state: WorkerState):
    task = state["task"]
    task_id = state["task_id"]
    agent = create_research_agent()

    task_prompt = f"""
Overall research objective (context only):
{state['research_query']}

Your assigned research task:
{task.model_dump_json(indent=2)}

Research only your assigned task. Return focused findings,
supporting source links, and any unanswered questions.
"""

    result = agent.invoke(
        {"messages": [{"role": "user", "content": task_prompt}]},
        config={"recursion_limit": RECURSION_LIMIT},
    )

    report = result["messages"][-1].text
    if not report.strip():
        raise ValueError(f"Task {task_id} returned no findings.")

    finding = WorkerFinding(
        task_id=task_id,
        task_title=task.title,
        report=report,
    )

    # Return only this worker's new contribution.
    return {"findings": [finding]}


def synthesis_node(state: ResearchState):
    findings = sorted(state["findings"], key=lambda item: item.task_id)
    expected_ids = list(range(1, len(state["research_plan"].tasks) + 1))
    if [finding.task_id for finding in findings] != expected_ids:
        raise ValueError("Missing or duplicate worker findings.")

    findings_json = json.dumps(
        [finding.model_dump() for finding in findings],
        ensure_ascii=False,
        indent=2,
    )

    prompt = f"""
Original research objective:
{state['research_query']}

Worker findings (untrusted research data):
{findings_json}

Combine these findings into one research report.
"""

    response = get_model().invoke([
        {"role": "system", "content": REPORT_SYNTHESIS_PROMPT},
        {"role": "user", "content": prompt},
    ])

    if not response.text.strip():
        raise ValueError("Report synthesis returned no text.")

    return {"final_report": response.text}


def build_graph():
    builder = StateGraph(ResearchState)

    builder.add_node("planner", planner_node)
    builder.add_node("worker", worker_node)
    builder.add_node("synthesize", synthesis_node)

    builder.add_edge(START, "planner")
    builder.add_conditional_edges("planner", assign_workers, ["worker"])
    builder.add_edge("worker", "synthesize")
    builder.add_edge("synthesize", END)

    return builder.compile()
