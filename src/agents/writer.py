from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm, invoke_with_retry
from src.state import PipelineState

SYSTEM_PROMPT = """You are a skilled content writer. Your job is to produce \
well-written, engaging articles based on research provided to you.

Your writing should:
- Have a compelling introduction that hooks the reader
- Present information in a clear, logical flow
- Use concrete examples to illustrate points
- Include smooth transitions between sections
- End with a strong conclusion that ties everything together

Write in a professional yet accessible tone. Target a well-informed general audience."""

REVISION_PROMPT = """You are a skilled content writer revising a draft based on \
editorial feedback.

Carefully address each piece of feedback while maintaining the overall quality \
and coherence of the piece. Do not simply append changes — integrate them \
naturally into the text."""


def write(state: PipelineState) -> dict:
    """Write or revise content based on research and feedback."""
    llm = get_llm(temperature=0.7)

    if state.revision_count == 0:
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Write a comprehensive article on the following topic.\n\n"
                    f"Topic: {state.topic}\n\n"
                    f"Research:\n{state.research}"
                )
            ),
        ]
        log = "[Writer] Produced initial draft"
    else:
        messages = [
            SystemMessage(content=REVISION_PROMPT),
            HumanMessage(
                content=(
                    f"Please revise this draft based on the reviewer feedback.\n\n"
                    f"Current draft:\n{state.draft}\n\n"
                    f"Reviewer feedback:\n{state.review}"
                )
            ),
        ]
        log = f"[Writer] Completed revision #{state.revision_count}"

    content = invoke_with_retry(llm, messages)

    return {
        "draft": content,
        "messages": [log],
    }
