"""EdgeContract — represents a directed semantic connection between two canonical nodes."""
from dataclasses import dataclass, asdict
from typing import Any, Dict

from surfaces.cli.runtime.index.contracts.index_contract import RelationshipKind


@dataclass
class EdgeContract:
    source_uri: str
    target_uri: str
    relationship: RelationshipKind
    evidence_id: str

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["relationship"] = self.relationship.value
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EdgeContract":
        rel_str = data["relationship"]
        data["relationship"] = RelationshipKind[rel_str] if rel_str in RelationshipKind.__members__ else RelationshipKind.USES
        return cls(**data)
