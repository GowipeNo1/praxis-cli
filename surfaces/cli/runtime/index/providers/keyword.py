"""KeywordProvider — builds inverted keyword indexes for fast symbol and claim retrieval."""
from surfaces.cli.core.paths import flatten_repo_slug
import json
import re
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.index.contracts.index_contract import canonical_uri
from surfaces.cli.core.errors import IndexBuildError

_WORD_RE = re.compile(r"\w+")


class KeywordProvider:
    index_name: str = "keyword"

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
        index: Dict[str, List[str]] = {}

        def add_to_index(word: str, uri: str) -> None:
            w = word.lower()
            if w not in index:
                index[w] = []
            if uri not in index[w]:
                index[w].append(uri)

        # Index entity names
        for ent in entities:
            uri = canonical_uri(repo_name, "entity", ent.name)
            for word in _WORD_RE.findall(ent.name):
                add_to_index(word, uri)

        # Index claims
        for claim in claims:
            uri = canonical_uri(repo_name, "claim", claim.id)
            for word in _WORD_RE.findall(f"{claim.subject} {claim.predicate} {claim.object}"):
                add_to_index(word, uri)

        try:
            with open(self._path(repo_name), "w", encoding="utf-8") as fh:
                json.dump(index, fh, indent=2)
        except (IOError, OSError) as exc:
            raise IndexBuildError(f"Keyword index write failed: {exc}")

        return {"total_keywords": len(index)}

    def search(self, repo_name: str, query: str, **kwargs) -> List[Dict[str, Any]]:
        target = self._path(repo_name)
        if not target.exists():
            return []
        try:
            with open(target, "r", encoding="utf-8") as fh:
                index = json.load(fh)
        except Exception:
            return []

        words = _WORD_RE.findall(query.lower())
        if not words:
            return []

        # Intersect matches
        results = set(index.get(words[0], []))
        for word in words[1:]:
            results.intersection_update(index.get(word, []))

        return [{"uri": r} for r in sorted(results)]

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError):
                pass
