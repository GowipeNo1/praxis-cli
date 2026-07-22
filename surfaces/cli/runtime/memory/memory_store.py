"""MemoryStore — append-only, file-based temporal memory store."""
from __future__ import annotations
import json
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List

from .contracts.memory_contract import MemoryRecord
from .contracts.memory_query import MemoryQuery


class MemoryStore:
    """Persists MemoryRecords as newline-delimited JSON (JSONL).

    Each workspace gets its own records.jsonl file under:
        <root>/results/memory/<workspace>/records.jsonl
    """

    def __init__(self, root: Path, workspace: str) -> None:
        self._root = root
        self._workspace = workspace
        self._records_file = root / "results" / "memory" / workspace / "records.jsonl"

    def _ensure_dir(self) -> None:
        self._records_file.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: MemoryRecord) -> None:
        """Write a single record to the JSONL file (append-only)."""
        self._ensure_dir()
        with open(self._records_file, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record.to_dict()) + "\n")

    def load_all(self) -> List[MemoryRecord]:
        """Load every record from disk."""
        if not self._records_file.exists():
            return []
        records: List[MemoryRecord] = []
        with open(self._records_file, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    records.append(MemoryRecord.from_dict(json.loads(line)))
        return records

    def query(self, q: MemoryQuery) -> List[MemoryRecord]:
        """Return records matching the query filter."""
        results = self.load_all()

        if q.source:
            results = [r for r in results if r.source == q.source]
        if q.memory_type:
            results = [r for r in results if r.memory_type == q.memory_type]
        if q.tag:
            results = [r for r in results if q.tag in r.tags]
        if q.workspace:
            results = [r for r in results if r.workspace == q.workspace]
        if q.repository:
            results = [r for r in results if r.repository == q.repository]
        if q.since:
            results = [r for r in results if r.timestamp >= q.since]
        if q.until:
            results = [r for r in results if r.timestamp <= q.until]

        # Most-recent first
        results.sort(key=lambda r: r.timestamp, reverse=True)
        return results[: q.limit]

    def purge(self, older_than_days: int) -> int:
        """Remove records older than N days. Returns count removed."""
        all_records = self.load_all()
        cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
        cutoff_str = cutoff.isoformat()

        kept = [r for r in all_records if r.timestamp >= cutoff_str]
        removed = len(all_records) - len(kept)

        if removed:
            self._ensure_dir()
            with open(self._records_file, "w", encoding="utf-8") as fh:
                for r in kept:
                    fh.write(json.dumps(r.to_dict()) + "\n")

        return removed
