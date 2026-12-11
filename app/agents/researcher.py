from langchain.agents import create_agent
from app.models import get_model
from app.prompts import RESEARCH_AGENT_PROMPT
from app.tools.research import get_research_tools


def create_research_agent():
    return create_agent(
        model=get_model(),
        tools=get_research_tools(),
        system_prompt=RESEARCH_AGENT_PROMPT,
    )
