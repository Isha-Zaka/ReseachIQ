from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from app.models import get_model
from app.prompts import CLAIM_VERIFICATION_PROMPT
from app.schemas import VerificationResult
from app.tools.research import get_research_tools
from app.evidence import EvidenceRegistry
from app.tools.mcp_tools import get_mcp_tools


def create_verification_agent(registry: EvidenceRegistry, source_scope: str = "web"):
    return create_agent(model=get_model(), tools=get_research_tools(registry) + get_mcp_tools(registry, source_scope),
                        system_prompt=CLAIM_VERIFICATION_PROMPT,
                        response_format=ToolStrategy(VerificationResult))
