"""ConnectorResult — the typed, complete output of a connector query."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class ConnectorResult:
    """Carries the answer, provenance, and the full context that generated it.

    context_package is the ContextPackage assembled before the model was called.
    prompt_used is the exact string sent to the model (after formatting).
    These two fields together make every AI response fully auditable.
    """
    answer: str
    connector_id: str
    model: str
    question: str
    duration_ms: int
    prompt_used: str
    dry_run: bool
    metadata: Dict[str, Any] = field(default_factory=dict)
    # ContextPackage stored as dict to avoid circular imports in tests
    context_summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "answer": self.answer,
            "connector_id": self.connector_id,
            "model": self.model,
            "question": self.question,
            "duration_ms": self.duration_ms,
            "prompt_used": self.prompt_used,
            "dry_run": self.dry_run,
            "metadata": self.metadata,
            "context_summary": self.context_summary,
        }
