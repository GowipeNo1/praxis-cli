"""
CompilerService — workspace-level compiler execution manager.
Loads Chunks, executes compilers, resolves dependencies, and saves Knowledge IR.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.chunk.chunk_store import ChunkStore
from surfaces.cli.runtime.compiler.compiler import KnowledgeCompiler
from surfaces.cli.runtime.compiler.registry import ChunkCompilerRegistry
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError,
    ChunkBuildError,
    CompilerBuildError,
)
from surfaces.cli.core.paths import flatten_repo_slug


class CompilerService:
    def __init__(
        self,
        repo_repository: RepositoryRepository,
        chunk_store: ChunkStore,
        registry: ChunkCompilerRegistry,
        knowledge_dir: Path,
        workspace_name: str,
    ) -> None:
        self._repo_repository = repo_repository
        self._chunk_store = chunk_store
        self._registry = registry
        self._compiler = KnowledgeCompiler(registry)
        self._knowledge_dir = knowledge_dir
        self._workspace = workspace_name

    def _path(self, repo_name: str) -> Path:
        return self._knowledge_dir / f"{flatten_repo_slug(repo_name)}.json"

    def exists(self, repo_name: str) -> bool:
        return self._path(repo_name).exists()

    def build_repository(
        self,
        repo_name: str,
    ) -> Tuple[List[EntityContract], List[ClaimContract], List[RelationshipContract]]:
        """Compile a repository's Chunk IR into de-duplicated Knowledge IR."""
        if not self._repo_repository.exists(repo_name):
            raise RepositoryNotFoundError(
                f"Repository \'{repo_name}\' is not registered."
            )
        if not self._chunk_store.exists(repo_name):
            raise ChunkBuildError(
                f"No chunks built for \'{repo_name}\'. "
                f"Run \'praxis chunk build {repo_name}\' first."
            )

        chunks = self._chunk_store.load(repo_name)
        entities, claims, relationships = self._compiler.compile(chunks, self._workspace)

        # Save to knowledge store
        self._knowledge_dir.mkdir(parents=True, exist_ok=True)
        target = self._path(repo_name)

        payload = {
            "repository": repo_name,
            "workspace": self._workspace,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "entity_count": len(entities),
            "claim_count": len(claims),
            "relationship_count": len(relationships),
            "entities": [e.to_dict() for e in entities],
            "claims": [c.to_dict() for c in claims],
            "relationships": [r.to_dict() for r in relationships],
        }

        try:
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
        except (IOError, OSError) as exc:
            raise CompilerBuildError(f"Failed to save compiled knowledge: {exc}")

        return entities, claims, relationships

    def build_workspace(self) -> Dict[str, Tuple]:
        """Compile Knowledge IR for all repositories in the workspace."""
        results = {}
        for repo in self._repo_repository.list():
            if repo.enabled and self._chunk_store.exists(repo.name):
                try:
                    results[repo.name] = self.build_repository(repo.name)
                except (RepositoryNotFoundError, ChunkBuildError, CompilerBuildError):
                    pass
        return results

    def load_knowledge(
        self,
        repo_name: str,
    ) -> Tuple[List[EntityContract], List[ClaimContract], List[RelationshipContract]]:
        """Load compiled Knowledge IR from disk."""
        target = self._path(repo_name)
        if not target.exists():
            raise CompilerBuildError(
                f"No compiled knowledge for \'{repo_name}\'. Run \'praxis compile build {repo_name}\' first."
            )
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise CompilerBuildError(f"Corrupted knowledge store: {exc}")
        except (IOError, OSError) as exc:
            raise CompilerBuildError(f"Failed to read knowledge file: {exc}")

        entities = [EntityContract.from_dict(e) for e in data.get("entities", [])]
        claims = [ClaimContract.from_dict(c) for c in data.get("claims", [])]
        relationships = [RelationshipContract.from_dict(r) for r in data.get("relationships", [])]
        return entities, claims, relationships

    def refresh_repository(
        self,
        repo_name: str,
    ) -> Tuple[List[EntityContract], List[ClaimContract], List[RelationshipContract]]:
        return self.build_repository(repo_name)

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError) as exc:
                raise CompilerBuildError(f"Failed to delete knowledge file: {exc}")
