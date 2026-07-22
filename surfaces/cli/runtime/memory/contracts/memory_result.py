"""MemoryResult — wraps a list of MemoryRecord entries with query metadata."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List

from .memory_contract import MemoryRecord
from .memory_query import MemoryQuery


@dataclass
class MemoryResult:
    records: List[MemoryRecord]
    total: int
    duration_ms: int
    query: MemoryQuery

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "duration_ms": self.duration_ms,
            "records": [r.to_dict() for r in self.records],
            "query": {
                "source": self.query.source,
                "memory_type": self.query.memory_type,
                "tag": self.query.tag,
                "since": self.query.since,
                "until": self.query.until,
                "limit": self.query.limit,
                "workspace": self.query.workspace,
                "repository": self.query.repository,
            },
        }
