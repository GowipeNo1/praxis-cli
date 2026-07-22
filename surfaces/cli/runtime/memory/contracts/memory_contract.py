"""MemoryRecord — canonical unit of temporal memory in Praxis OS."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional


MEMORY_TYPES = frozenset({
    "OBSERVATION",
    "DECISION",
    "STATE_TRANSITION",
    "VIOLATION",
    "EXECUTION",
})


@dataclass
class MemoryRecord:
    record_id: str
    memory_type: str          # one of MEMORY_TYPES
    source: str               # layer that wrote it (compiler, policy, …)
    timestamp: str            # ISO-8601
    payload: Dict             # structured state snapshot
    workspace: str
    repository: Optional[str] = None
    correlation_id: Optional[str] = None   # links to event_id if triggered by event
    tags: List[str] = field(default_factory=list)

    # ── serialisation ──────────────────────────────────────────────────────
    def to_dict(self) -> Dict:
        return {
            "record_id": self.record_id,
            "memory_type": self.memory_type,
            "source": self.source,
            "timestamp": self.timestamp,
            "payload": self.payload,
            "workspace": self.workspace,
            "repository": self.repository,
            "correlation_id": self.correlation_id,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, d: Dict) -> "MemoryRecord":
        return cls(
            record_id=d["record_id"],
            memory_type=d["memory_type"],
            source=d["source"],
            timestamp=d["timestamp"],
            payload=d.get("payload", {}),
            workspace=d["workspace"],
            repository=d.get("repository"),
            correlation_id=d.get("correlation_id"),
            tags=d.get("tags", []),
        )
