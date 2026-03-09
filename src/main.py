"""Multi-agent content pipeline — CLI entry point."""

import argparse
import sys

from src.graph import build_graph
from src.state import PipelineState


def run(topic: str, max_revisions: int = 2) -> str:
    """Run the full pipeline and return the final content."""
    graph = build_graph()

    initial_state = PipelineState(topic=topic, max_revisions=max_revisions)
    final_state = graph.invoke(initial_state)

    # Print agent activity log
    print("\n--- Agent Activity Log ---")
    for msg in final_state["messages"]:
        print(f"  {msg}")
    print("--------------------------\n")

    return final_state["final_content"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Multi-agent content pipeline powered by LangGraph + Gemini"
    )
    parser.add_argument("topic", help="Topic to research and write about")
    parser.add_argument(
        "--max-revisions",
        type=int,
        default=2,
        help="Maximum revision rounds (default: 2)",
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Write final content to a file instead of stdout",
    )
    args = parser.parse_args()

    print(f"Starting multi-agent pipeline for: {args.topic}\n")

    content = run(args.topic, max_revisions=args.max_revisions)

    if args.output:
        with open(args.output, "w") as f:
            f.write(content)
        print(f"Final content written to {args.output}")
    else:
        print("=== Final Content ===\n")
        print(content)


if __name__ == "__main__":
    main()
