"""MemoryQuery — structured filter for querying temporal memory."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class MemoryQuery:
    source: Optional[str] = None
    memory_type: Optional[str] = None
    tag: Optional[str] = None
    since: Optional[str] = None   # ISO-8601 lower bound (inclusive)
    until: Optional[str] = None   # ISO-8601 upper bound (inclusive)
    limit: int = 100
    workspace: Optional[str] = None
    repository: Optional[str] = None
