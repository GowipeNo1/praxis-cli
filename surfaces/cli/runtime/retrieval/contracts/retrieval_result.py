"""RetrievalResult — represents a single matched entity/document/claim/chunk in retrieval."""
from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class RetrievalResult:
    uri: str
    score: float
    evidence: Any
    source: str
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
