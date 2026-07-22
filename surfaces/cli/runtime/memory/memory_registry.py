"""MemoryRegistry — schema registry for memory sources."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class MemorySourceSpec:
    source: str
    name: str
    description: str
    supported_types: List[str] = field(default_factory=list)


class MemoryRegistry:
    """Maps source identifiers to descriptive metadata."""

    def __init__(self) -> None:
        self._sources: Dict[str, MemorySourceSpec] = {}

    def register(self, spec: MemorySourceSpec) -> None:
        self._sources[spec.source] = spec

    def get(self, source: str) -> Optional[MemorySourceSpec]:
        return self._sources.get(source)

    def list_sources(self) -> List[str]:
        return sorted(self._sources.keys())

    def is_registered(self, source: str) -> bool:
        return source in self._sources


def build_default_registry() -> MemoryRegistry:
    """Build a MemoryRegistry pre-populated with all Praxis OS layers."""
    reg = MemoryRegistry()
    specs = [
        MemorySourceSpec("compiler", "Knowledge Compiler", "Compilation pipeline state transitions",
                         ["STATE_TRANSITION", "OBSERVATION"]),
        MemorySourceSpec("index", "Knowledge Index", "Index build and update events",
                         ["STATE_TRANSITION", "EXECUTION"]),
        MemorySourceSpec("graph", "Knowledge Graph", "Graph construction and topology changes",
                         ["STATE_TRANSITION", "OBSERVATION"]),
        MemorySourceSpec("retrieval", "Hybrid Retrieval", "Query execution and result observations",
                         ["EXECUTION", "OBSERVATION"]),
        MemorySourceSpec("policy", "Policy Engine", "Policy evaluation decisions and violations",
                         ["DECISION", "VIOLATION"]),
        MemorySourceSpec("workflow", "Workflow Runtime", "Workflow task execution records",
                         ["EXECUTION", "STATE_TRANSITION"]),
        MemorySourceSpec("event", "Event Runtime", "Event dispatch and subscription records",
                         ["EXECUTION", "OBSERVATION"]),
        MemorySourceSpec("scanner", "Repository Scanner", "Scan manifest changes",
                         ["STATE_TRANSITION", "OBSERVATION"]),
    ]
    for spec in specs:
        reg.register(spec)
    return reg
