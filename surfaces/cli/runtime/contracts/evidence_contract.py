"""EvidenceContract — records the provenance and verification path of compiled knowledge."""
from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class EvidenceContract:
    repository: str
    document: str       # Relative path from repository root
    chunk: str          # Parent chunk ID
    start_line: int     # 1-indexed
    end_line: int       # 1-indexed
    checksum: str       # SHA-256 of the chunk text

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EvidenceContract":
        return cls(**data)
