"""ResponseQuery — typed entry point to ResponseRuntime.process()."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class ResponseQuery:
    """Everything needed to dispatch a question through the full OS pipeline.

    ResponseRuntime wraps ConnectorRuntime, so all connector options are forwarded
    transparently via context_query_kwargs and connector_id.
    """
    question: str
    connector_id: str = "local"
    workspace: str = "default"
    repository: str = ""
    dry_run: bool = True
    confidence_threshold: float = 0.5
    enable_routing: bool = True     # allow ResponseRouter to trigger OS actions
    context_query_kwargs: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "connector_id": self.connector_id,
            "workspace": self.workspace,
            "repository": self.repository,
            "dry_run": self.dry_run,
            "confidence_threshold": self.confidence_threshold,
            "enable_routing": self.enable_routing,
        }
