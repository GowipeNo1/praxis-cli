"""SymbolProvider — builds navigation symbol tables and enforces symbol uniqueness."""
from surfaces.cli.core.paths import flatten_repo_slug
import json
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.index.contracts.index_contract import SymbolContract
from surfaces.cli.core.errors import DuplicateSymbolError, IndexBuildError


class SymbolProvider:
    index_name: str = "symbol"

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
        symbols: Dict[str, Dict[str, Any]] = {}

        for ent in entities:
            if ent.kind in ("Class", "Function", "Method"):
                path_key = f"{ent.repository}/{ent.document}/{ent.name}"
                if path_key in symbols:
                    raise DuplicateSymbolError(
                        f"Duplicate symbol path found: \'{path_key}\'. "
                        f"Symbols must be unique within a document."
                    )
                sym = SymbolContract(
                    id=ent.id,
                    name=ent.name,
                    kind=ent.kind,
                    repository=ent.repository,
                    document=ent.document,
                    entity_id=ent.id,
                    path=path_key,
                )
                symbols[path_key] = sym.to_dict()

        try:
            with open(self._path(repo_name), "w", encoding="utf-8") as fh:
                json.dump(symbols, fh, indent=2)
        except (IOError, OSError) as exc:
            raise IndexBuildError(f"Symbol index write failed: {exc}")

        return {"total_symbols": len(symbols)}

    def search(self, repo_name: str, query: str, **kwargs) -> List[Dict[str, Any]]:
        target = self._path(repo_name)
        if not target.exists():
            return []
        try:
            with open(target, "r", encoding="utf-8") as fh:
                symbols = json.load(fh)
        except Exception:
            return []

        return [
            v for k, v in symbols.items()
            if query.lower() in k.lower() or query.lower() in v["name"].lower()
        ]

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError):
                pass
