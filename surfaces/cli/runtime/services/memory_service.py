"""MemoryService — orchestrates append, query, timeline, purge, and summary."""
from __future__ import annotations
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from surfaces.cli.runtime.memory.contracts.memory_contract import MemoryRecord
from surfaces.cli.runtime.memory.contracts.memory_query import MemoryQuery
from surfaces.cli.runtime.memory.contracts.memory_result import MemoryResult
from surfaces.cli.runtime.memory.memory_store import MemoryStore
from surfaces.cli.runtime.memory.memory_registry import build_default_registry


class MemoryService:
    """Orchestrates all temporal memory operations.

    Args:
        workspace_dir: Workspace root path (used to resolve results dir).
        workspace:     Active workspace name.
    """

    def __init__(self, workspace_dir: Path, workspace: str = "default") -> None:
        self._workspace = workspace
        self._store = MemoryStore(workspace_dir, workspace)
        self._registry = build_default_registry()

    # ── write ──────────────────────────────────────────────────────────────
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
    ) -> MemoryRecord:
        record = MemoryRecord(
            record_id=str(uuid.uuid4()),
            memory_type=memory_type,
            source=source,
            timestamp=datetime.now(timezone.utc).isoformat(),
            payload=payload,
            workspace=workspace or self._workspace,
            repository=repository,
            correlation_id=correlation_id,
            tags=tags or [],
        )
        self._store.append(record)
        return record

    # ── read ───────────────────────────────────────────────────────────────
    def query(self, q: MemoryQuery) -> MemoryResult:
        start = time.perf_counter()
        records = self._store.query(q)
        duration = int((time.perf_counter() - start) * 1000)
        return MemoryResult(records=records, total=len(records), duration_ms=duration, query=q)

    def timeline(self, source: str) -> List[MemoryRecord]:
        """Return records for a source ordered oldest-first."""
        q = MemoryQuery(source=source, limit=10_000)
        records = self._store.query(q)
        # Oldest first for timeline
        return sorted(records, key=lambda r: r.timestamp)

    # ── aggregate ──────────────────────────────────────────────────────────
    def summary(self) -> Dict[str, Any]:
        all_records = self._store.load_all()
        sources: Dict[str, int] = {}
        types: Dict[str, int] = {}
        for r in all_records:
            sources[r.source] = sources.get(r.source, 0) + 1
            types[r.memory_type] = types.get(r.memory_type, 0) + 1
        return {
            "total_records": len(all_records),
            "sources": sources,
            "types": types,
            "workspace": self._workspace,
            "registered_sources": self._registry.list_sources(),
        }

    # ── maintenance ────────────────────────────────────────────────────────
    def purge(self, older_than_days: int) -> int:
        return self._store.purge(older_than_days)
