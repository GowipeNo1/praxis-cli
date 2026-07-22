"""Document Intermediate Representation (Document IR) — Sprint 34."""
from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class DocumentContract:
    """
    Canonical normalized representation of a single repository file.

    Every parser produces exactly this shape regardless of source language.
    All downstream stages (chunk, embed, graph) consume this contract and never
    read repository files directly.
    """
    id: str           # uuid5(NAMESPACE_URL, workspace/repository/path)
    workspace: str
    repository: str
    path: str         # Relative to repository root, forward slashes
    language: str
    mime_type: str
    parser: str       # parser_name of the provider that created this document
    encoding: str     # Detected encoding (utf-8 / utf-8-sig / utf-16 / latin-1)
    checksum: str     # sha256 from FileContract — verified at build time
    size: int
    modified_at: str  # ISO-8601 UTC from FileContract
    text: str         # Full normalized text content
    metadata: Dict[str, Any]  # Parser-specific lightweight metadata

    # Reserved for Sprint 35+ — always zero in Sprint 34
    chunk_count: int = 0
    claim_count: int = 0
    embedding_count: int = 0
    graph_node_count: int = 0
    token_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentContract":
        valid = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in valid})
