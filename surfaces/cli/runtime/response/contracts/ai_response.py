"""AIResponse — normalized, OS-native output from any AI connector.

Design principle: ConnectorResult carries raw, provider-specific output.
AIResponse is what the OS understands. Every downstream OS runtime (Memory,
Workflow, Policy, CLI) consumes AIResponse — never ConnectorResult directly.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List


class ResponseClass(str, Enum):
    """Deterministic classification of an AI response."""
    INFORMATIONAL = "INFORMATIONAL"   # answer only, no action needed
    ACTIONABLE    = "ACTIONABLE"      # model requested an OS action
    AMBIGUOUS     = "AMBIGUOUS"       # confidence below threshold
    ERROR         = "ERROR"           # validation failed / model refused


@dataclass
class Citation:
    """A source reference extracted from an AI answer."""
    source: str      # "knowledge" | "memory" | "policy" | "workflow" | "event"
    reference: str   # file path, record_id, policy_id, etc.
    excerpt: str     # the relevant text fragment

    def to_dict(self) -> Dict[str, Any]:
        return {"source": self.source, "reference": self.reference, "excerpt": self.excerpt}


@dataclass
class ResponseAction:
    """An OS action the AI has implicitly or explicitly requested."""
    action_type: str    # "remember" | "trigger_workflow" | "evaluate_policy" | "output"
    payload: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"action_type": self.action_type, "payload": self.payload}


@dataclass
class AIResponse:
    """Normalized, OS-native response — the OS understands this, not ConnectorResult."""
    # Core answer
    raw_text: str
    answer: str
    confidence: float                          # 0.0–1.0 heuristic

    # Provenance
    connector_id: str
    model: str
    question: str
    duration_ms: int
    dry_run: bool

    # Extracted content
    citations: List[Citation] = field(default_factory=list)
    actions: List[ResponseAction] = field(default_factory=list)
    structured_data: Dict[str, Any] = field(default_factory=dict)
    classification: ResponseClass = ResponseClass.INFORMATIONAL

    # Routing
    routed_to: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "raw_text": self.raw_text,
            "answer": self.answer,
            "confidence": round(self.confidence, 4),
            "connector_id": self.connector_id,
            "model": self.model,
            "question": self.question,
            "duration_ms": self.duration_ms,
            "dry_run": self.dry_run,
            "citations": [c.to_dict() for c in self.citations],
            "actions": [a.to_dict() for a in self.actions],
            "structured_data": self.structured_data,
            "classification": self.classification.value,
            "routed_to": self.routed_to,
            "metadata": self.metadata,
        }
