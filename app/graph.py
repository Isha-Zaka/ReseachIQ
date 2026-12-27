import json
from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from app.state import ResearchState, WorkerState
from app.schemas import WorkerFinding, VerificationResult, WorkerOutput, ReportOutline
from app.evidence import EvidenceRegistry, validate_worker_output, merge_evidence
from app.report import render_report
from app.config import (
    RECURSION_LIMIT, VERIFIER_RECURSION_LIMIT, MAX_REVISION_ROUNDS,
)
from app.models import get_model
from app.prompts import OUTLINE_PROMPT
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
        "review_evidence": [],
        "scholarly_used": any(t.source_scope == "scholarly" for t in plan.tasks),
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
    registry = EvidenceRegistry(f"worker-{task_id}")
    agent = create_research_agent(registry, task.source_scope)

    task_prompt = f"""
Overall research objective (context only):
{state['research_query']}

Your assigned research task:
{task.model_dump_json(indent=2)}

Research only your assigned task. Return structured claims with evidence IDs,
verbatim supporting quotes, and unanswered questions.
"""

    result = agent.invoke(
        {"messages": [{"role": "user", "content": task_prompt}]},
        config={"recursion_limit": RECURSION_LIMIT},
    )

    output = result.get("structured_response")
    if not isinstance(output, WorkerOutput):
        raise ValueError(f"Worker {task_id} returned no structured output.")
    finding = validate_worker_output(task_id, task.title, output, registry.snapshot())
    finding.issues.extend(registry.notes())
    return {"findings": [finding]}


def checked_findings(state: ResearchState) -> list[WorkerFinding]:
    findings = sorted(state["findings"], key=lambda item: item.task_id)
    expected_ids = list(range(1, state["dispatched_count"] + 1))
    if [item.task_id for item in findings] != expected_ids:
        raise ValueError("Missing or duplicate worker findings.")
    return findings


def research_context(state: ResearchState) -> str:
    findings = checked_findings(state)
    evidence = merge_evidence(findings, state["review_evidence"])
    # Supply exact claim quotes and evidence metadata; avoid sending all
    # full retrieved pages to the reviewer at once. It can re-extract pages.
    return json.dumps({
        "research_query": state["research_query"],
        "original_plan": state["research_plan"].model_dump(),
        "findings": [f.model_dump(exclude={"evidence"}) for f in findings],
        "evidence_index": [e.model_dump(exclude={"text"}) for e in evidence.values()],
        "previous_reviews": [v.model_dump() for v in state["verification_history"]],
    }, ensure_ascii=False, indent=2)


def verification_node(state: ResearchState):
    findings = checked_findings(state)
    all_evidence = merge_evidence(findings, state["review_evidence"])
    registry = EvidenceRegistry(f"review-{len(state['verification_history'])+1}",
                                known_urls=[e.url for e in all_evidence.values()])
    scope = "scholarly" if state.get("scholarly_used", False) or any(e.kind == "metadata" for e in all_evidence.values()) else "web"
    agent = create_verification_agent(registry, scope)
    result = agent.invoke(
        {"messages": [{"role": "user", "content": research_context(state)}]},
        config={"recursion_limit": VERIFIER_RECURSION_LIMIT},
    )
    review = result.get("structured_response")
    if not isinstance(review, VerificationResult):
        raise ValueError("Verifier returned no valid structured review.")
    valid_ids = {c.claim_id for f in findings for c in f.claims}
    approved = list(dict.fromkeys(cid for cid in review.approved_claim_ids if cid in valid_ids))
    unknown = set(review.approved_claim_ids) - valid_ids
    data = review.model_dump()
    data["approved_claim_ids"] = approved
    if registry.notes():
        data["evidence_notes"] += "\nTool availability: " + "; ".join(registry.notes())
    if unknown or (review.verdict == "ready" and not approved):
        gaps = list(review.gaps)
        if unknown:
            gaps.append("Reviewer referenced unknown claim IDs; those IDs were rejected.")
        if not approved:
            gaps.append("No approved claims available.")
        data.update(verdict="incomplete", gaps=gaps, follow_up_tasks=[])
    review = VerificationResult.model_validate(data)
    return {
        "verification_history": [*state["verification_history"], review],
        "review_evidence": [*state["review_evidence"], *registry.snapshot()],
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
        "scholarly_used": state.get("scholarly_used", False) or any(t.source_scope == "scholarly" for t in tasks),
        "revision_round": state["revision_round"] + 1,
        "dispatched_count": state["dispatched_count"] + len(tasks),
    }


def synthesis_node(state: ResearchState):
    review = state["verification_history"][-1]
    findings = checked_findings(state)
    approved = set(review.approved_claim_ids)
    claims = [c for f in findings for c in f.claims if c.claim_id in approved]
    evidence = merge_evidence(findings, state["review_evidence"])
    status = "reviewed" if review.verdict == "ready" else "partial"
    gaps = list(review.gaps)
    if review.verdict == "needs_research":
        gaps.append("Maximum follow-up research rounds reached.")
    rejected_count = sum(len(f.claims) for f in findings) - len(claims)
    if rejected_count:
        gaps.append(f"{rejected_count} candidate claim(s) omitted after review.")
    if claims:
        model = get_model().with_structured_output(ReportOutline, method="json_schema")
        outline = model.invoke([
            {"role": "system", "content": OUTLINE_PROMPT},
            {"role": "user", "content": json.dumps({
                "objective": state["research_query"],
                "claims": [{"claim_id": c.claim_id, "statement": c.statement} for c in claims],
            }, ensure_ascii=False)},
        ])
    else:
        outline = None
    if not isinstance(outline, ReportOutline):
        ids = [c.claim_id for c in claims]
        outline = ReportOutline(summary_claim_ids=ids[:5], ordered_claim_ids=ids)
    return {"final_report": render_report(claims, evidence, outline, status, gaps),
            "report_status": status}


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
