"""ContextContract — represents serving context, statistics, and diagnostics."""
from dataclasses import dataclass, asdict
from typing import Any, Dict, List

from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult


@dataclass
class ContextContract:
    query: str
    results: List[RetrievalResult]
    statistics: Dict[str, Any]
    diagnostics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "results": [r.to_dict() for r in self.results],
            "statistics": self.statistics,
            "diagnostics": self.diagnostics,
        }
