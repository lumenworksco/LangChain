from __future__ import annotations

import operator
from dataclasses import dataclass, field
from typing import Annotated


@dataclass
class PipelineState:
    """Shared state flowing through the multi-agent pipeline."""

    topic: str = ""
    research: str = ""
    draft: str = ""
    review: str = ""
    final_content: str = ""
    revision_count: int = 0
    max_revisions: int = 2
    messages: Annotated[list[str], operator.add] = field(default_factory=list)
