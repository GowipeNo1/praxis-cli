"""ContextPackage — the assembled, structured context handed to any AI connector."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .context_metadata import ContextMetadata
from .context_query import ContextQuery


@dataclass
class ContextPackage:
    """Immutable bundle of knowledge, memory, policies, workflows, and events.

    Every AI connector receives one of these — it never calls lower-level runtimes
    directly.  The package is always typed and always introspectable.
    """
    query: ContextQuery
    workspace: str
    timestamp: str

    knowledge: List[Dict] = field(default_factory=list)   # serialised retrieval results
    memory: List[Dict] = field(default_factory=list)       # serialised MemoryRecord dicts
    policies: List[Dict] = field(default_factory=list)     # serialised EvaluationContract dicts
    workflows: List[Dict] = field(default_factory=list)    # serialised ExecutionContract dicts
    events: List[Dict] = field(default_factory=list)       # serialised EventContract dicts
    metadata: Optional[ContextMetadata] = None

    # ── serialisation ────────────────────────────────────────────────────────
    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": {
                "question": self.query.question,
                "workspace": self.query.workspace,
                "repository": self.query.repository,
                "include_knowledge": self.query.include_knowledge,
                "include_memory": self.query.include_memory,
                "include_policies": self.query.include_policies,
                "include_workflows": self.query.include_workflows,
                "include_events": self.query.include_events,
            },
            "workspace": self.workspace,
            "timestamp": self.timestamp,
            "knowledge": self.knowledge,
            "memory": self.memory,
            "policies": self.policies,
            "workflows": self.workflows,
            "events": self.events,
            "metadata": self.metadata.to_dict() if self.metadata else {},
        }
