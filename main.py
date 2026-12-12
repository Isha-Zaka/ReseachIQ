from langgraph.errors import GraphRecursionError

from app.config import MAX_CONCURRENCY, validate_config
from app.graph import build_graph


def main():
    research_query = input("Enter your research objective: ").strip()
    if not research_query:
        print("Research objective is required.")
        return

    try:
        validate_config()
        graph = build_graph()
        total_tasks = 0
        completed = set()

        for update in graph.stream(
            {"research_query": research_query, "findings": []},
            config={
                "recursion_limit": 30,
                "max_concurrency": MAX_CONCURRENCY,
            },
            stream_mode="updates",
        ):
            if "planner" in update:
                plan = update["planner"]["research_plan"]
                total_tasks = len(plan.tasks)
                print("\nRESEARCH PLAN\n")
                for index, task in enumerate(plan.tasks, start=1):
                    print(f"{index}. {task.title}")
                print(f"\nDispatching {total_tasks} tasks "
                      f"(concurrency limit: {MAX_CONCURRENCY})...", flush=True)

            if "worker" in update:
                for finding in update["worker"]["findings"]:
                    completed.add(finding.task_id)
                    print(f"[{len(completed)}/{total_tasks}] "
                          f"Worker {finding.task_id} returned findings: "
                          f"{finding.task_title}", flush=True)

            if "synthesize" in update:
                print("\nFINAL RESEARCH REPORT\n")
                print(update["synthesize"]["final_report"])

    except GraphRecursionError:
        print("Research reached its execution limit before completing.")
    except ValueError as exc:
        print(f"Unable to complete research: {exc}")


if __name__ == "__main__":
    main()
