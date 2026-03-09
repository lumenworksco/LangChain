from langchain_core.messages import HumanMessage, SystemMessage

from src.config import get_llm, invoke_with_retry
from src.state import PipelineState

SYSTEM_PROMPT = """You are a senior editor and content reviewer. Your job is to \
critically evaluate written content and provide actionable feedback.

Evaluate the content on:
1. **Accuracy** — Are claims well-supported? Any factual errors?
2. **Clarity** — Is the writing clear and easy to follow?
3. **Structure** — Is the piece well-organized with logical flow?
4. **Engagement** — Does it hold the reader's attention?
5. **Completeness** — Are there important angles or details missing?

Provide your verdict as either APPROVE or REVISE.
- APPROVE means the content is ready for publication.
- REVISE means the content needs changes (list specific, actionable improvements).

Start your response with your verdict on the first line: either "VERDICT: APPROVE" \
or "VERDICT: REVISE", then provide your detailed feedback below."""


def review(state: PipelineState) -> dict:
    """Review the draft and provide feedback."""
    llm = get_llm(temperature=0.2)

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(
            content=(
                f"Review the following article draft.\n\n"
                f"Topic: {state.topic}\n\n"
                f"Research brief (for fact-checking):\n{state.research}\n\n"
                f"Draft to review:\n{state.draft}"
            )
        ),
    ]

    content = invoke_with_retry(llm, messages)

    return {
        "review": content,
        "messages": [f"[Reviewer] Review #{state.revision_count + 1} completed"],
    }
