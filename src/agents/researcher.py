from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm, invoke_with_retry
from src.state import PipelineState

SYSTEM_PROMPT = """You are an expert research analyst. Your job is to deeply research \
a given topic and produce a comprehensive research brief.

Your research brief should include:
- Key facts and data points
- Different perspectives and viewpoints
- Recent developments or trends
- Relevant examples or case studies
- Potential counterarguments or controversies

Be thorough, factual, and well-organized. Use bullet points and clear headings."""


def research(state: PipelineState) -> dict:
    """Gather research on the given topic."""
    llm = get_llm(temperature=0.3)

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(
            content=f"Research the following topic thoroughly:\n\n{state.topic}"
        ),
    ]

    content = invoke_with_retry(llm, messages)

    return {
        "research": content,
        "messages": [f"[Researcher] Completed research on: {state.topic}"],
    }
