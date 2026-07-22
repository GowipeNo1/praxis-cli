"""EntityContract — represents a compiled knowledge entity."""
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


@dataclass
class EntityContract:
    id: str           # uuid5(NAMESPACE_URL, workspace/repository/document/chunk/name)
    name: str
    kind: str         # Workspace, Repository, Authentication, User, API, Database, Class, Function, Policy, Config
    repository: str
    document: str     # Relative file path
    chunk: str        # Chunk ID reference
    evidence_id: str  # References EvidenceContract ID (deterministic checksum)
    metadata: Dict[str, Any]

    # Reserved fields for later phases
    embedding_id: Optional[str] = None
    graph_node_id: Optional[str] = None
    vector: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EntityContract":
        valid = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in valid})
