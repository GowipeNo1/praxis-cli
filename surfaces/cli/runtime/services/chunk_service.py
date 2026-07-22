"""
ChunkService — orchestrates structural chunking at the workspace level.
Integrates directly with DocumentStore and updates document chunk counts.
"""
from typing import Dict, List

from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.document.document_store import DocumentStore
from surfaces.cli.runtime.chunk.chunk_store import ChunkStore
from surfaces.cli.runtime.chunk.registry import ChunkRegistry
from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError,
    DocumentBuildError,
    ChunkBuildError,
    ChunkerNotFoundError,
    ChunkError,
)


class ChunkService:
    def __init__(
        self,
        repo_repository: RepositoryRepository,
        document_store: DocumentStore,
        chunk_store: ChunkStore,
        registry: ChunkRegistry,
    ) -> None:
        self._repo_repository = repo_repository
        self._document_store = document_store
        self._chunk_store = chunk_store
        self._registry = registry

    def build_repository(self, repo_name: str) -> List[ChunkContract]:
        """Convert all DocumentContracts in a repository into ChunkContracts."""
        if not self._repo_repository.exists(repo_name):
            raise RepositoryNotFoundError(
                f"Repository \'{repo_name}\' is not registered."
            )
        if not self._document_store.exists(repo_name):
            raise DocumentBuildError(
                f"No documents built for \'{repo_name}\'. "
                f"Run \'praxis document build {repo_name}\' first."
            )

        documents = self._document_store.load(repo_name)
        all_chunks: List[ChunkContract] = []

        for doc in documents:
            try:
                chunker = self._registry.resolve(doc.language)
                doc_chunks = chunker.chunk(doc)
                all_chunks.extend(doc_chunks)
                # Update parent document contract chunk count
                doc.chunk_count = len(doc_chunks)
            except (ChunkerNotFoundError, ChunkError, OSError):
                doc.chunk_count = 0

        # Save modified documents (with updated chunk counts) and generated chunks
        self._document_store.save(repo_name, documents)
        self._chunk_store.save(repo_name, all_chunks)
        return all_chunks

    def build_workspace(self) -> Dict[str, List[ChunkContract]]:
        """Build chunks for all registered repositories with compiled Document IR."""
        results: Dict[str, List[ChunkContract]] = {}
        for repo in self._repo_repository.list():
            if repo.enabled and self._document_store.exists(repo.name):
                try:
                    results[repo.name] = self.build_repository(repo.name)
                except (RepositoryNotFoundError, DocumentBuildError, ChunkBuildError):
                    pass
        return results

    def list_chunks(self, repo_name: str) -> List[ChunkContract]:
        """List all generated chunks for a repository."""
        if not self._chunk_store.exists(repo_name):
            raise ChunkBuildError(
                f"No chunks built for \'{repo_name}\'. Run \'praxis chunk build {repo_name}\' first."
            )
        return self._chunk_store.load(repo_name)

    def refresh_repository(self, repo_name: str) -> List[ChunkContract]:
        """Force rebuild chunks from current Document IR."""
        return self.build_repository(repo_name)
