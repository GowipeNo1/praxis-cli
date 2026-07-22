"""ContextMetadata — assembly diagnostics attached to every ContextPackage."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class ContextMetadata:
    build_duration_ms: int = 0
    sources_consulted: List[str] = field(default_factory=list)
    knowledge_count: int = 0
    memory_count: int = 0
    policy_count: int = 0
    workflow_count: int = 0
    event_count: int = 0
    assembly_version: str = "1.5.0"

    def to_dict(self) -> Dict:
        return {
            "build_duration_ms": self.build_duration_ms,
            "sources_consulted": self.sources_consulted,
            "knowledge_count": self.knowledge_count,
            "memory_count": self.memory_count,
            "policy_count": self.policy_count,
            "workflow_count": self.workflow_count,
            "event_count": self.event_count,
            "assembly_version": self.assembly_version,
        }
