from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy

from app.models import get_model
from app.prompts import VERIFICATION_AGENT_PROMPT
from app.schemas import VerificationResult
from app.tools.research import get_research_tools


def create_verification_agent():
    return create_agent(
        model=get_model(),
        tools=get_research_tools(),
        system_prompt=VERIFICATION_AGENT_PROMPT,
        response_format=ToolStrategy(VerificationResult),
    )
