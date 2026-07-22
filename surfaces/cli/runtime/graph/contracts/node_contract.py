"""NodeContract — represents a unique vertex in the canonical Knowledge Graph."""
from dataclasses import dataclass, asdict
from typing import Any, Dict, List

from surfaces.cli.runtime.index.contracts.index_contract import EntityKind


@dataclass
class NodeContract:
    uri: str
    kind: EntityKind
    label: str
    metadata: Dict[str, Any]
    evidence_ids: List[str]  # Provenance references

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["kind"] = self.kind.value
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NodeContract":
        kind_str = data["kind"]
        data["kind"] = EntityKind[kind_str] if kind_str in EntityKind.__members__ else EntityKind.CLASS
        return cls(**data)
