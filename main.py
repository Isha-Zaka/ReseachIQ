import json
from pathlib import Path
from uuid import uuid4
from langgraph.errors import GraphRecursionError
from app.config import MAX_CONCURRENCY, PARENT_RECURSION_LIMIT, validate_config
from app.graph import build_graph


def main():
    query = input("Enter your research objective: ").strip()
    if not query:
        print("Research objective is required.")
        return
    try:
        validate_config()
        findings = []
        reviews = []
        review_evidence = []
        for update in build_graph().stream(
            {"research_query": query, "findings": []},
            config={"recursion_limit": PARENT_RECURSION_LIMIT,
                    "max_concurrency": MAX_CONCURRENCY},
            stream_mode="updates",
        ):
            if "planner" in update:
                print("\nINITIAL RESEARCH PLAN")
                for task in update["planner"]["round_tasks"]:
                    print(f"- {task.title}")
            if "worker" in update:
                for finding in update["worker"]["findings"]:
                    findings.append(finding)
                    print(f"Worker {finding.task_id}: {len(finding.claims)} citation-valid claims — {finding.task_title}", flush=True)
            if "verify" in update:
                reviews = update["verify"]["verification_history"]
                review_evidence = update["verify"]["review_evidence"]
                review = reviews[-1]
                print(f"\nReview {len(reviews)}: {review.verdict}", flush=True)
                for gap in review.gaps:
                    print(f"- {gap}")
            if "follow_up" in update:
                batch = update["follow_up"]
                print(f"\nFOLLOW-UP ROUND {batch['revision_round']}")
                for task in batch["round_tasks"]:
                    print(f"- {task.title}")
            if "synthesize" in update:
                print("\nFINAL RESEARCH REPORT\n")
                report = update["synthesize"]["final_report"]
                print(report)
                output = Path("outputs") / uuid4().hex
                output.mkdir(parents=True, exist_ok=False)
                (output / "report.md").write_text(report, encoding="utf-8")
                (output / "evidence.json").write_text(json.dumps({
                    "research_query": query,
                    "report_status": update["synthesize"]["report_status"],
                    "findings": [f.model_dump() for f in sorted(findings, key=lambda f: f.task_id)],
                    "reviews": [r.model_dump() for r in reviews],
                    "review_evidence": [e.model_dump() for e in review_evidence],
                }, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"Saved report and evidence to {output}")
    except GraphRecursionError:
        print("Research reached a graph execution limit before completing.")
    except ValueError as exc:
        print(f"Unable to complete research: {exc}")


if __name__ == "__main__":
    main()
