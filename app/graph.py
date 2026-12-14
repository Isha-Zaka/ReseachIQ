import json
from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from app.state import ResearchState, WorkerState
from app.schemas import WorkerFinding, VerificationResult
from app.config import (
    RECURSION_LIMIT, VERIFIER_RECURSION_LIMIT, MAX_REVISION_ROUNDS,
)
from app.models import get_model
from app.prompts import REPORT_SYNTHESIS_PROMPT, REPORT_REVIEW_INSTRUCTIONS
from app.agents.planner import create_research_plan
from app.agents.researcher import create_research_agent
from app.agents.verifier import create_verification_agent


def planner_node(state: ResearchState):
    plan = create_research_plan(state["research_query"])
    return {
        "research_plan": plan,
        "round_tasks": plan.tasks,
        "revision_round": 0,
        "dispatched_count": len(plan.tasks),
        "verification_history": [],
    }


def assign_workers(state: ResearchState) -> list[Send]:
    tasks = state["round_tasks"]
    first_id = state["dispatched_count"] - len(tasks) + 1
    return [
        Send("worker", {
            "research_query": state["research_query"],
            "task_id": task_id,
            "task": task,
        })
        for task_id, task in enumerate(tasks, start=first_id)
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


def checked_findings(state: ResearchState) -> list[WorkerFinding]:
    findings = sorted(state["findings"], key=lambda item: item.task_id)
    expected_ids = list(range(1, state["dispatched_count"] + 1))
    if [item.task_id for item in findings] != expected_ids:
        raise ValueError("Missing or duplicate worker findings.")
    return findings


def research_context(state: ResearchState) -> str:
    return json.dumps({
        "research_query": state["research_query"],
        "original_plan": state["research_plan"].model_dump(),
        "findings": [f.model_dump() for f in checked_findings(state)],
        "previous_reviews": [v.model_dump() for v in state["verification_history"]],
    }, ensure_ascii=False, indent=2)


def verification_node(state: ResearchState):
    agent = create_verification_agent()
    result = agent.invoke(
        {"messages": [{"role": "user", "content": research_context(state)}]},
        config={"recursion_limit": VERIFIER_RECURSION_LIMIT},
    )
    review = result.get("structured_response")
    if not isinstance(review, VerificationResult):
        raise ValueError("Verifier returned no valid structured review.")
    return {
        "verification_history": [*state["verification_history"], review]
    }


def route_after_verification(state: ResearchState) -> Literal["follow_up", "synthesize"]:
    review = state["verification_history"][-1]
    if (review.verdict == "needs_research"
            and state["revision_round"] < MAX_REVISION_ROUNDS):
        return "follow_up"
    return "synthesize"


def follow_up_node(state: ResearchState):
    review = state["verification_history"][-1]
    tasks = review.follow_up_tasks
    return {
        "round_tasks": tasks,
        "revision_round": state["revision_round"] + 1,
        "dispatched_count": state["dispatched_count"] + len(tasks),
    }


def synthesis_node(state: ResearchState):
    review = state["verification_history"][-1]
    status = "reviewed" if review.verdict == "ready" else "partial"
    if status == "reviewed":
        reason = "Reviewer identified no material unresolved gaps; accuracy is not guaranteed."
    elif review.verdict == "needs_research":
        reason = "Maximum follow-up research rounds reached."
    else:
        reason = "Reviewer identified gaps without actionable follow-up tasks."

    response = get_model().invoke([
        {"role": "system", "content": REPORT_SYNTHESIS_PROMPT + REPORT_REVIEW_INSTRUCTIONS},
        {"role": "user", "content": (
            research_context(state) + "\n\nReport status: " + status
            + "\nStopping reason: " + reason
            + "\nGenerate a report using the findings and verification history."
        )},
    ])
    if not response.text.strip():
        raise ValueError("Report synthesis returned no text.")

    # Do not rely on the LLM to disclose that research stopped with gaps.
    prefix = f"**Research status: {status.upper()}** — {reason}\n\n"
    if status == "partial":
        prefix += "**Unresolved research gaps:**\n" + "\n".join(
            f"- {gap}" for gap in review.gaps
        ) + "\n\n"
    return {"final_report": prefix + response.text, "report_status": status}


def build_graph():
    builder = StateGraph(ResearchState)
    builder.add_node("planner", planner_node)
    builder.add_node("worker", worker_node)
    builder.add_node("verify", verification_node)
    builder.add_node("follow_up", follow_up_node)
    builder.add_node("synthesize", synthesis_node)

    builder.add_edge(START, "planner")
    builder.add_conditional_edges("planner", assign_workers, ["worker"])
    builder.add_edge("worker", "verify")
    builder.add_conditional_edges("verify", route_after_verification)
    builder.add_conditional_edges("follow_up", assign_workers, ["worker"])
    builder.add_edge("synthesize", END)
    return builder.compile()
