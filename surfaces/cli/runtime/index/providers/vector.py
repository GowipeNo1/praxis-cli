"""VectorProvider — generates and stores document chunk vector embeddings."""
from surfaces.cli.core.paths import flatten_repo_slug
import json
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.index.provider import IndexProvider
from surfaces.cli.core.errors import IndexBuildError


class VectorProvider:
    index_name: str = "vector"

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
        # Vector stubs: generate mock 128-dim vectors for each entity
        payload = {}
        for ent in entities:
            # Simple hash-based deterministic vector
            val = float(hash(ent.id) % 100) / 100.0
            payload[ent.id] = [val] * 128

        try:
            with open(self._path(repo_name), "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
        except (IOError, OSError) as exc:
            raise IndexBuildError(f"Vector write failed: {exc}")

        return {"provider": "mock-local", "dimension": 128, "indexed_vectors": len(payload)}

    def search(self, repo_name: str, query: str, **kwargs) -> List[Dict[str, Any]]:
        target = self._path(repo_name)
        if not target.exists():
            return []
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            return []
        # Return exact or mock score matches
        return [{"id": k, "score": 1.0} for k in data.keys() if query.lower() in k.lower()]

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError):
                pass
