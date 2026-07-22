"""ContextRuntime — public OS API for context assembly."""
from __future__ import annotations
from typing import Any, Dict, Optional

from .contracts.context_query import ContextQuery
from .contracts.context_package import ContextPackage


class ContextRuntime:
    """Stable public interface for assembling AI context.

    This is the ONLY entry point that AI connectors (Sprint 45) are permitted
    to call.  Direct access to KnowledgeRuntime, MemoryRuntime, or
    PolicyRuntime from a connector is a layering violation.
    """

    def __init__(self, service: Any) -> None:
        self._service = service
        self._last_package: Optional[ContextPackage] = None

    def build(self, question: str, **kwargs) -> ContextPackage:
        """Assemble a ContextPackage for the given question.

        Keyword args are forwarded to ContextQuery (workspace, repository,
        include_* flags, *_limit values).
        """
        q = ContextQuery(question=question, **{k: v for k, v in kwargs.items()})
        package = self._service.build(q)
        self._last_package = package
        return package

    def render(self, package: ContextPackage) -> str:
        """Produce a human-readable text rendering of the package."""
        return self._service.render_text(package)

    def summary(self) -> Dict:
        """Return aggregate build statistics."""
        return self._service.summary()

    def explain(self) -> Dict:
        """Return metadata for the last build operation."""
        if self._last_package is None:
            return {}
        meta = self._last_package.metadata
        return meta.to_dict() if meta else {}
