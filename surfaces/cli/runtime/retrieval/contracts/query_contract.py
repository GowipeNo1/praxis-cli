"""QueryContract — encapsulates query details, constraints, and filters."""
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class QueryContract:
    query: str
    filters: Dict[str, Any] = field(default_factory=dict)
    max_results: int = 10
    search_modes: List[str] = field(default_factory=list)
