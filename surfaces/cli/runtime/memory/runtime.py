"""MemoryRuntime — public OS API for temporal memory."""
from __future__ import annotations
from typing import Any, Dict, List, Optional


class MemoryRuntime:
    """Stable, versioned public interface to the Memory Layer.

    All higher-level consumers (AI connectors, dashboards, audit tools)
    must access memory exclusively through this class.
    """

    def __init__(self, service) -> None:
        self._service = service
        self._last_result: Optional[Any] = None

    def remember(
        self,
        source: str,
        memory_type: str,
        payload: Dict,
        *,
        workspace: str = "default",
        repository: Optional[str] = None,
        correlation_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ):
        """Append a new MemoryRecord. Returns the created record."""
        record = self._service.remember(
            source=source,
            memory_type=memory_type,
            payload=payload,
            workspace=workspace,
            repository=repository,
            correlation_id=correlation_id,
            tags=tags or [],
        )
        self._last_result = record
        return record

    def query(self, **kwargs):
        """Query temporal memory. Accepts MemoryQuery field kwargs."""
        from .contracts.memory_query import MemoryQuery
        q = MemoryQuery(**{k: v for k, v in kwargs.items() if v is not None})
        result = self._service.query(q)
        self._last_result = result
        return result

    def timeline(self, source: str):
        """Return ordered temporal slice for a single source layer."""
        result = self._service.timeline(source)
        self._last_result = result
        return result

    def summary(self) -> Dict[str, Any]:
        """Return aggregate statistics across all memory records."""
        return self._service.summary()

    def purge(self, older_than_days: int) -> int:
        """Remove records older than N days."""
        return self._service.purge(older_than_days)

    def explain(self) -> Dict[str, Any]:
        """Return last operation metadata."""
        if self._last_result is None:
            return {}
        if hasattr(self._last_result, "to_dict"):
            return self._last_result.to_dict()
        return {"record_id": getattr(self._last_result, "record_id", None)}
