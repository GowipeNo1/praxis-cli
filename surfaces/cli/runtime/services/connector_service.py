"""ConnectorService — orchestrates connector dispatch and tracks statistics."""
from __future__ import annotations
from collections import defaultdict
from typing import Any, Dict, List

from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
from surfaces.cli.runtime.connector.contracts.connector_result import ConnectorResult
from surfaces.cli.runtime.connector.connector_registry import ConnectorRegistry, build_default_registry
from surfaces.cli.core.errors import ConnectorError


class ConnectorService:
    """Wires together registry, context runtime, and memory recording.

    Args:
        context_runtime:  ContextRuntime instance.
        memory_service:   MemoryService for recording executions (optional).
    """

    def __init__(
        self,
        context_runtime: Any,
        memory_service: Any = None,
        registry: Any = None,
    ) -> None:
        self._context_runtime = context_runtime
        self._memory_svc = memory_service
        self._registry: ConnectorRegistry = registry or build_default_registry()

        # Session statistics
        self._total_queries = 0
        self._total_duration_ms = 0
        self._per_connector: Dict[str, int] = defaultdict(int)

    # ── primary ───────────────────────────────────────────────────────────────
    def query(self, request: ConnectorRequest) -> ConnectorResult:
        """Dispatch request to the appropriate connector."""
        if request.connector_id not in self._registry:
            raise ConnectorError(
                f"Unknown connector: {request.connector_id!r}. "
                f"Available: {self._registry.list_ids()}"
            )

        connector = self._registry.get(request.connector_id)
        result = connector.query(request, self._context_runtime)

        # Track statistics
        self._total_queries += 1
        self._total_duration_ms += result.duration_ms
        self._per_connector[result.connector_id] += 1

        # Record to memory (non-blocking)
        if self._memory_svc is not None:
            try:
                self._memory_svc.remember(
                    source="connector",
                    memory_type="EXECUTION",
                    payload={
                        "connector_id": result.connector_id,
                        "model": result.model,
                        "question": result.question[:200],
                        "duration_ms": result.duration_ms,
                        "dry_run": result.dry_run,
                        "context_sources": result.context_summary.get("sources_consulted", []),
                    },
                    workspace=request.workspace,
                )
            except Exception:
                pass

        return result

    def list_connectors(self) -> List[str]:
        return self._registry.list_ids()

    def summary(self) -> Dict:
        avg = (self._total_duration_ms // self._total_queries) if self._total_queries else 0
        return {
            "total_queries": self._total_queries,
            "total_duration_ms": self._total_duration_ms,
            "avg_duration_ms": avg,
            "per_connector": dict(self._per_connector),
            "registered_connectors": self._registry.list_ids(),
        }
