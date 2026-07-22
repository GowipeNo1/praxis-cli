"""ClaimContract — represents an asserted fact or semantic connection with confidence and evidence."""
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


@dataclass
class ClaimContract:
    id: str           # uuid5(NAMESPACE_URL, subject/predicate/object)
    subject: str
    predicate: str    # owns, contains, defines, validates, calls, etc.
    object: str
    confidence: float # 0.0 to 1.0
    evidence: str     # References EvidenceContract ID
    metadata: Dict[str, Any]

    # Reserved fields for later phases
    embedding_id: Optional[str] = None
    graph_node_id: Optional[str] = None
    vector: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ClaimContract":
        valid = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in valid})
