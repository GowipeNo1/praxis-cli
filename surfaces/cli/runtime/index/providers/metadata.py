"""MetadataProvider — enables fast filtering on entity kinds, relationships, and compiler stats."""
from surfaces.cli.core.paths import flatten_repo_slug
import json
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.core.errors import IndexBuildError


class MetadataProvider:
    index_name: str = "metadata"

    def __init__(self, store_dir: Path) -> None:
        self.store_dir = store_dir

    def _path(self, repo_name: str) -> Path:
        return self.store_dir / f"{flatten_repo_slug(repo_name)}.json"

    def build(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> Dict[str, Any]:
        return self.update(repo_name, workspace, entities, claims, relationships)

    def update(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> Dict[str, Any]:
        self.store_dir.mkdir(parents=True, exist_ok=True)
        
        kinds = {}
        for ent in entities:
            kinds[ent.kind] = kinds.get(ent.kind, 0) + 1

        rel_types = {}
        for rel in relationships:
            rel_types[rel.type] = rel_types.get(rel.type, 0) + 1

        payload = {
            "repository": repo_name,
            "entity_count": len(entities),
            "claim_count": len(claims),
            "relationship_count": len(relationships),
            "entity_kinds": kinds,
            "relationship_types": rel_types,
        }

        try:
            with open(self._path(repo_name), "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
        except (IOError, OSError) as exc:
            raise IndexBuildError(f"Metadata index write failed: {exc}")

        return payload

    def search(self, repo_name: str, query: str, **kwargs) -> List[Dict[str, Any]]:
        target = self._path(repo_name)
        if not target.exists():
            return []
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            return []
        return [data]

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError):
                pass
