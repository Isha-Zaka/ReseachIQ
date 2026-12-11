from langgraph.errors import GraphRecursionError
from app.config import validate_config
from app.graph import build_graph


def main():
    research_query = input("Enter your research objective: ").strip()
    if not research_query:
        print("Research objective is required.")
        return

    try:
        validate_config()
        graph = build_graph()
        result = graph.invoke({"research_query": research_query})

        print("\nRESEARCH PLAN\n")
        for index, task in enumerate(result["research_plan"].tasks, start=1):
            print(f"{index}. {task.title}")
            print(f"   Objective: {task.objective}")
            for question in task.questions:
                print(f"   - {question}")

        print("\nFINAL RESEARCH REPORT\n")
        print(result["final_report"])
    except GraphRecursionError:
        print("Research reached its execution limit before completing.")
    except ValueError as exc:
        print(f"Unable to complete research: {exc}")


if __name__ == "__main__":
    main()
