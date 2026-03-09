"""Multi-agent content pipeline — interactive rich terminal UI."""

import os
import re
import time

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.rule import Rule
from rich.table import Table

from src.config import MODEL
from src.graph import build_graph
from src.state import PipelineState

console = Console()

OUTPUT_DIR = "output"

# ── Pretty labels for each graph node ────────────────────────────────────────
NODE_META = {
    "research": {"icon": "\U0001f50d", "style": "cyan", "working": "Researching topic..."},
    "write":    {"icon": "\u270f\ufe0f ", "style": "green", "working": "Writing draft..."},
    "review":   {"icon": "\U0001f9d0", "style": "yellow", "working": "Reviewing draft..."},
    "increment_revision": {"icon": "\U0001f504", "style": "magenta", "working": "Routing..."},
    "finalize": {"icon": "\u2705", "style": "white", "working": "Finalizing..."},
}


# ═══════════════════════════════════════════════════════════════════════════════
#  Welcome screen
# ═══════════════════════════════════════════════════════════════════════════════
def print_welcome() -> None:
    logo = r"""
     _                    ____ _           _
    | |    __ _ _ __   __ / ___| |__   __ _(_)_ __
    | |   / _` | '_ \ / _` |   | '_ \ / _` | | '_ \
    | |__| (_| | | | | (_| |___| | | | (_| | | | | |
    |_____\__,_|_| |_|\__, ____|_| |_|\__,_|_|_| |_|
                       |___/
    """
    console.print(f"[bold bright_blue]{logo}[/bold bright_blue]")
    console.print(
        Panel(
            "[bold]Multi-Agent Content Pipeline[/bold]\n\n"
            "A team of AI agents will [cyan]research[/cyan], "
            "[green]write[/green], and [yellow]review[/yellow] "
            "an article for you.\n\n"
            f"[dim]Model: {MODEL}\n"
            f"Provider: HuggingFace (free tier)[/dim]",
            border_style="bright_blue",
            padding=(1, 3),
        )
    )
    console.print()


# ═══════════════════════════════════════════════════════════════════════════════
#  Pipeline display helpers
# ═══════════════════════════════════════════════════════════════════════════════
def _truncate(text: str, max_lines: int = 12) -> str:
    lines = text.strip().split("\n")
    if len(lines) <= max_lines:
        return text.strip()
    return "\n".join(lines[:max_lines]) + f"\n[dim]... ({len(lines) - max_lines} more lines)[/dim]"


def print_run_header(topic: str, max_revisions: int) -> None:
    console.print()
    console.print(Rule("[bold bright_blue]Pipeline Run[/bold bright_blue]"))
    console.print()
    tbl = Table.grid(padding=(0, 2))
    tbl.add_column(style="dim", justify="right")
    tbl.add_column()
    tbl.add_row("Topic", f"[bold]{topic}[/bold]")
    tbl.add_row("Model", f"[dim]{MODEL}[/dim]")
    tbl.add_row("Revisions", f"[dim]up to {max_revisions}[/dim]")
    console.print(tbl)
    console.print()


def print_agent_output(node_name: str, node_output: dict, revision_count: int) -> None:
    meta = NODE_META.get(node_name, {"icon": "\u2022", "style": "white", "working": ""})

    if node_name == "research":
        console.print(Panel(
            _truncate(node_output["research"], 15),
            title=f'{meta["icon"]}  Research Brief',
            title_align="left",
            border_style="cyan",
            padding=(1, 2),
        ))
    elif node_name == "write":
        label = "Initial Draft" if revision_count == 0 else f"Revision #{revision_count}"
        console.print(Panel(
            _truncate(node_output["draft"], 10),
            title=f'{meta["icon"]}  {label}',
            title_align="left",
            border_style="green",
            padding=(1, 2),
        ))
    elif node_name == "review":
        review_text = node_output["review"]
        approved = review_text.startswith("VERDICT: APPROVE")
        badge = "[bold green]\u2705 APPROVED[/bold green]" if approved else "[bold red]\U0001f504 REVISE[/bold red]"
        body_lines = review_text.strip().split("\n")[1:]  # skip VERDICT line
        body = _truncate("\n".join(body_lines), 10)
        console.print(Panel(
            f"{badge}\n\n{body}",
            title=f'{meta["icon"]}  Review #{revision_count + 1}',
            title_align="left",
            border_style="yellow",
            padding=(1, 2),
        ))
    elif node_name == "increment_revision":
        rev = node_output["revision_count"]
        console.print(f"  \U0001f504 [magenta]Sending back for revision #{rev}...[/magenta]")
    elif node_name == "finalize":
        console.print(f"  \u2705 [bold green]Content finalized![/bold green]")


# ── Spinner text for each upcoming step ───────────────────────────────────────
# Maps: (completed_node, is_revise) -> spinner text for the NEXT step.
def _next_spinner(node_name: str, node_output: dict, revision_count: int) -> str | None:
    """Return the spinner label for the step that follows *node_name*."""
    if node_name == "research":
        return "  \u270f\ufe0f   [green]Writing draft...[/green]"
    if node_name == "write":
        return f"  \U0001f9d0  [yellow]Reviewing {'draft' if revision_count == 0 else f'revision #{revision_count}'}...[/yellow]"
    if node_name == "review":
        approved = node_output.get("review", "").startswith("VERDICT: APPROVE")
        if approved:
            return "  \u2705  [white]Finalizing...[/white]"
        return "  \U0001f504  [magenta]Preparing revision...[/magenta]"
    if node_name == "increment_revision":
        rev = node_output.get("revision_count", revision_count)
        return f"  \u270f\ufe0f   [green]Revising draft (#{rev})...[/green]"
    return None


# ═══════════════════════════════════════════════════════════════════════════════
#  Pipeline runner
# ═══════════════════════════════════════════════════════════════════════════════
def run_pipeline(topic: str, max_revisions: int) -> str:
    print_run_header(topic, max_revisions)

    graph = build_graph()
    initial_state = PipelineState(topic=topic, max_revisions=max_revisions)
    revision_count = 0
    final_content = ""

    # Start with a spinner for the first step (research)
    status = console.status(
        "  \U0001f50d  [cyan]Researching topic...[/cyan]",
        spinner="dots",
    )
    status.start()

    for chunk in graph.stream(initial_state, stream_mode="updates"):
        node_name = list(chunk.keys())[0]
        node_output = chunk[node_name]

        # Stop spinner, show the completed step's output
        status.stop()

        if node_name == "increment_revision":
            revision_count = node_output["revision_count"]
        if node_name == "finalize":
            final_content = node_output["final_content"]

        console.print()
        print_agent_output(node_name, node_output, revision_count)

        # Start spinner for the next step
        next_label = _next_spinner(node_name, node_output, revision_count)
        if next_label:
            status = console.status(next_label, spinner="dots")
            status.start()

    return final_content


# ═══════════════════════════════════════════════════════════════════════════════
#  File helpers
# ═══════════════════════════════════════════════════════════════════════════════
def _slug(topic: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:50]
    return slug or "article"


def auto_save(topic: str, content: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = f"{_slug(topic)}.md"
    path = os.path.join(OUTPUT_DIR, filename)
    # Avoid overwriting: add a suffix
    counter = 1
    while os.path.exists(path):
        path = os.path.join(OUTPUT_DIR, f"{_slug(topic)}_{counter}.md")
        counter += 1
    with open(path, "w") as f:
        f.write(content)
    return path


# ═══════════════════════════════════════════════════════════════════════════════
#  Post-run menu
# ═══════════════════════════════════════════════════════════════════════════════
def post_run_menu(topic: str, content: str, elapsed: float, saved_path: str) -> str:
    """Show options after a pipeline run. Returns the user's choice key."""
    console.print()
    console.print(Rule("[bold bright_green]Done[/bold bright_green]"))
    console.print()
    console.print(f"  \U0001f4be  Saved to [bold underline]{saved_path}[/bold underline]")
    console.print(f"  \u23f1   Completed in [bold]{elapsed:.1f}s[/bold]")
    console.print()

    menu = Table.grid(padding=(0, 2))
    menu.add_column(style="bold bright_blue", justify="right")
    menu.add_column()
    menu.add_row("[1]", "View the full article in the terminal")
    menu.add_row("[2]", "Save a copy to a custom path")
    menu.add_row("[3]", "Generate a new article")
    menu.add_row("[4]", "Quit")
    console.print(Panel(menu, title="\U0001f4cb  What next?", title_align="left", border_style="bright_blue", padding=(1, 2)))

    choice = Prompt.ask(
        "  Choose",
        choices=["1", "2", "3", "4"],
        default="1",
    )
    return choice


# ═══════════════════════════════════════════════════════════════════════════════
#  Main interactive loop
# ═══════════════════════════════════════════════════════════════════════════════
def main() -> None:
    print_welcome()

    while True:
        # ── Get topic ────────────────────────────────────────────────────
        console.print(Rule(style="dim"))
        topic = Prompt.ask("\n  \U0001f4dd  [bold]Enter a topic[/bold]").strip()
        if not topic:
            console.print("  [dim]No topic entered. Try again.[/dim]")
            continue

        max_revisions = IntPrompt.ask(
            "  \U0001f504  [bold]Max revision rounds[/bold]",
            default=2,
        )

        # ── Run pipeline ─────────────────────────────────────────────────
        start = time.time()
        try:
            content = run_pipeline(topic, max_revisions=max_revisions)
        except KeyboardInterrupt:
            console.print("\n\n  [yellow]Pipeline interrupted.[/yellow]\n")
            continue
        except Exception as exc:
            console.print(f"\n  [bold red]Error:[/bold red] {exc}\n")
            continue
        elapsed = time.time() - start

        # ── Auto-save ────────────────────────────────────────────────────
        saved_path = auto_save(topic, content)

        # ── Post-run menu loop ───────────────────────────────────────────
        while True:
            choice = post_run_menu(topic, content, elapsed, saved_path)

            if choice == "1":
                # View full article
                console.print()
                console.print(Rule("[bold bright_green]\U0001f4f0 Final Article[/bold bright_green]"))
                console.print()
                console.print(Markdown(content))
                console.print()
                console.print(Rule(style="dim"))

            elif choice == "2":
                # Save to custom path
                custom_path = Prompt.ask("  \U0001f4c1  [bold]Save to[/bold]", default=f"{_slug(topic)}.md")
                parent = os.path.dirname(custom_path)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(custom_path, "w") as f:
                    f.write(content)
                console.print(f"  \u2705  Saved to [underline]{custom_path}[/underline]")

            elif choice == "3":
                # Generate new — break inner loop, outer loop re-prompts
                break

            elif choice == "4":
                console.print("\n  [dim]Goodbye![/dim] \U0001f44b\n")
                return


if __name__ == "__main__":
    main()
