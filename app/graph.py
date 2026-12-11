from langgraph.graph import StateGraph, START, END
from app.state import ResearchState
from app.config import RECURSION_LIMIT
from app.agents.planner import create_research_plan
from app.agents.researcher import create_research_agent


def planner_node(state: ResearchState):
    plan = create_research_plan(state["research_query"])
    return {"research_plan": plan}


def research_node(state: ResearchState):
    agent = create_research_agent()
    research_query = state["research_query"]
    research_plan = state["research_plan"]

    task_prompt = f"""
Original research objective:
{research_query}

Research plan:
{research_plan.model_dump_json(indent=2)}

Execute all research tasks in this plan. Answer the specific
questions using reliable evidence and produce one comprehensive
research report with citations. Identify any incomplete tasks.
"""
    result = agent.invoke(
        {"messages": [{"role": "user", "content": task_prompt}]},
        config={"recursion_limit": RECURSION_LIMIT},
    )
    return {"final_report": result["messages"][-1].text}


def build_graph():
    builder = StateGraph(ResearchState)
    builder.add_node("planner", planner_node)
    builder.add_node("researcher", research_node)
    builder.add_edge(START, "planner")
    builder.add_edge("planner", "researcher")
    builder.add_edge("researcher", END)
    return builder.compile()
