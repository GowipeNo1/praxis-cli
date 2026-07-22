"""GraphManifest — records metadata for connected Knowledge Graph compilation."""
from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class GraphManifest:
    graph_version: str
    knowledge_version: str
    schema_version: str
    compiled_at: str
    checksum: str
    builder_version: str
    node_count: int
    edge_count: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphManifest":
        return cls(**data)
