"""ConnectorRequest — typed specification for a connector query."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class ConnectorRequest:
    """Everything needed to dispatch a question to an AI model.

    Context assembly flags are forwarded verbatim to ContextRuntime.build()
    via context_query_kwargs, keeping ConnectorRequest decoupled from the
    ContextQuery internals.
    """
    question: str
    workspace: str = "default"
    repository: str = ""
    connector_id: str = "local"      # which registered connector to use
    dry_run: bool = True             # True → return deterministic stub, no API call
    context_query_kwargs: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "workspace": self.workspace,
            "repository": self.repository,
            "connector_id": self.connector_id,
            "dry_run": self.dry_run,
            "context_query_kwargs": self.context_query_kwargs,
        }
