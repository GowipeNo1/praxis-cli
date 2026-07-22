from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


@dataclass
class FileContract:
    """Represents a single scanned file within a repository."""
    path: str             # Relative to repository root, forward slashes
    language: str         # Detected language string
    sha256: str           # SHA-256 hex digest of file contents
    size: int             # File size in bytes
    modified_at: str      # ISO-8601 UTC timestamp
    ignored: bool         # True if file was explicitly ignore-matched

    # Future extension points (Sprint 34+) — reserved, not populated yet
    parser: Optional[str] = None
    chunks: int = 0
    claims: int = 0
    embeddings: int = 0
    graph_nodes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FileContract":
        valid = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in valid})
