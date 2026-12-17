from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from app.models import get_model
from app.prompts import CLAIM_RESEARCH_PROMPT
from app.schemas import WorkerOutput
from app.tools.research import get_research_tools
from app.evidence import EvidenceRegistry


def create_research_agent(registry: EvidenceRegistry):
    return create_agent(model=get_model(), tools=get_research_tools(registry),
                        system_prompt=CLAIM_RESEARCH_PROMPT,
                        response_format=ToolStrategy(WorkerOutput))
