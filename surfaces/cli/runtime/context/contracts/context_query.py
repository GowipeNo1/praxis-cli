"""ContextQuery — structured request handed to ContextRuntime.build()."""
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class ContextQuery:
    """Specifies what sources to assemble for a given question.

    Design principle: callers opt-in to each source.  A lightweight Q&A
    connector only needs knowledge; a policy-audit connector needs all five.
    """
    question: str
    workspace: str = "default"
    repository: str = ""

    # Source inclusion flags
    include_knowledge: bool = True
    include_memory: bool = True
    include_policies: bool = True
    include_workflows: bool = False
    include_events: bool = False

    # Per-source limits
    memory_limit: int = 20
    knowledge_limit: int = 10
    event_limit: int = 10
