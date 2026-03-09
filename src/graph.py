from langgraph.graph import END, StateGraph

from src.agents.researcher import research
from src.agents.reviewer import review
from src.agents.writer import write
from src.state import PipelineState


def should_revise(state: PipelineState) -> str:
    """Decide whether to revise the draft or finalize it."""
    if state.revision_count >= state.max_revisions:
        return "finalize"
    if state.review.startswith("VERDICT: APPROVE"):
        return "finalize"
    return "revise"


def increment_revision(state: PipelineState) -> dict:
    """Bump the revision counter before sending back to the writer."""
    return {
        "revision_count": state.revision_count + 1,
        "messages": [f"[Router] Sending back for revision #{state.revision_count + 1}"],
    }


def finalize(state: PipelineState) -> dict:
    """Mark the draft as the final content."""
    return {
        "final_content": state.draft,
        "messages": ["[Pipeline] Content finalized and ready for publication"],
    }


def build_graph() -> StateGraph:
    """
    Build the multi-agent pipeline graph.

    Flow:
        research → write → review → (revise loop or finalize) → END
    """
    graph = StateGraph(PipelineState)

    # Add nodes
    graph.add_node("research", research)
    graph.add_node("write", write)
    graph.add_node("review", review)
    graph.add_node("increment_revision", increment_revision)
    graph.add_node("finalize", finalize)

    # Set entry point
    graph.set_entry_point("research")

    # Define edges
    graph.add_edge("research", "write")
    graph.add_edge("write", "review")
    graph.add_conditional_edges(
        "review",
        should_revise,
        {"revise": "increment_revision", "finalize": "finalize"},
    )
    graph.add_edge("increment_revision", "write")
    graph.add_edge("finalize", END)

    return graph.compile()
