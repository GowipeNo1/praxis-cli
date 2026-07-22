"""Contracts and Enums for Knowledge Index Runtime — Sprint 37."""
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Any, Dict


# ── Enums ─────────────────────────────────────────────────────────────────────

class EntityKind(Enum):
    CLASS = "CLASS"
    FUNCTION = "FUNCTION"
    METHOD = "METHOD"
    MODULE = "MODULE"
    PACKAGE = "PACKAGE"
    CONFIG = "CONFIG"
    POLICY = "POLICY"
    DATABASE = "DATABASE"
    TABLE = "TABLE"
    API = "API"
    PROJECT = "PROJECT"
    REPOSITORY = "REPOSITORY"
    WORKSPACE = "WORKSPACE"
    SECRET = "SECRET"
    ENVIRONMENT = "ENVIRONMENT"


class RelationshipKind(Enum):
    CONTAINS = "CONTAINS"
    CALLS = "CALLS"
    IMPORTS = "IMPORTS"
    INHERITS = "INHERITS"
    REFERENCES = "REFERENCES"
    IMPLEMENTS = "IMPLEMENTS"
    DEPENDS_ON = "DEPENDS_ON"
    USES = "USES"


# ── Contracts ─────────────────────────────────────────────────────────────────

@dataclass
class IndexContract:
    id: str
    index_type: str
    repository: str
    workspace: str
    schema_version: str
    compiler_version: str
    created_at: str
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "IndexContract":
        return cls(**data)


@dataclass
class ManifestContract:
    repository: str
    schema_version: str
    compiler_version: str
    knowledge_version: str
    source_checksum: str
    compiled_at: str
    duration_ms: int
    statistics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ManifestContract":
        return cls(**data)


@dataclass
class SymbolContract:
    id: str
    name: str
    kind: str
    repository: str
    document: str
    entity_id: str
    path: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SymbolContract":
        return cls(**data)


# ── Canonical Knowledge URI ───────────────────────────────────────────────────

def canonical_uri(repository: str, resource_type: str, identifier: str) -> str:
    """
    Generate a canonical URI for any compiled knowledge artifact.
    Format: praxis://workspace/{repository}/{resource_type}/{identifier}
    """
    norm_id = identifier.replace("\\", "/")
    return f"praxis://workspace/{repository}/{resource_type}/{norm_id}"
