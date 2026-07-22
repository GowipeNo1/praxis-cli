"""Chunk Intermediate Representation (Chunk IR) — Sprint 35."""
from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class ChunkContract:
    """
    Stable, deterministic structural unit of a document.

    All downstream processes (embeddings, claim extraction, graph reasoning)
    operate directly on ChunkContracts.
    """
    id: str           # uuid5(NAMESPACE_URL, workspace/repository/path/index)
    document_id: str  # References parent DocumentContract.id
    workspace: str
    repository: str
    path: str         # Relative to repository root, forward slashes
    language: str
    index: int        # 0-indexed position within the document
    start_line: int   # 1-indexed start line (inclusive)
    end_line: int     # 1-indexed end line (inclusive)
    checksum: str     # sha256 hex digest of the chunk text
    text: str         # The actual normalized text content of this chunk
    metadata: Dict[str, Any]  # Strategy-specific metadata

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChunkContract":
        valid = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in valid})
