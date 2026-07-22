"""
DocumentService — orchestrates document IR generation at the workspace level.
All document operations are isolated here; commands are thin adapters.
"""
from pathlib import Path
from typing import Dict, List, Optional

from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.scanner.manifest import ManifestStore
from surfaces.cli.runtime.document.document_store import DocumentStore
from surfaces.cli.runtime.parser.registry import ParserRegistry
from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError,
    ManifestError,
    DocumentBuildError,
    ParserError,
    EncodingError,
    ParserNotFoundError,
)


class DocumentService:
    def __init__(
        self,
        repo_repository: RepositoryRepository,
        manifest_store: ManifestStore,
        document_store: DocumentStore,
        registry: ParserRegistry,
        workspace_name: str,
    ) -> None:
        self._repo_repository = repo_repository
        self._manifest_store = manifest_store
        self._document_store = document_store
        self._registry = registry
        self._workspace = workspace_name

    # ── primary operations ─────────────────────────────────────────────────
    def build_repository(self, repo_name: str) -> List[DocumentContract]:
        """Parse all files in the scan manifest and persist the document IR."""
        if not self._repo_repository.exists(repo_name):
            raise RepositoryNotFoundError(
                f"Repository \'{repo_name}\' is not registered."
            )
        if not self._manifest_store.exists(repo_name):
            raise ManifestError(
                f"No scan manifest for \'{repo_name}\'. "
                f"Run \'praxis scan repository {repo_name}\' first."
            )
        repo_contract = self._repo_repository.load(repo_name)
        manifest = self._manifest_store.load(repo_name)
        repo_root = Path(repo_contract.path)

        documents: List[DocumentContract] = []
        for fc in manifest.files:
            full_path = repo_root / fc.path
            try:
                parser = self._registry.resolve(fc.language)
                doc = parser.parse(full_path, fc, self._workspace, repo_name)
                documents.append(doc)
            except (ParserError, EncodingError, ParserNotFoundError, OSError):
                continue  # Skip unprocessable files silently

        self._document_store.save(repo_name, documents)
        return documents

    def build_workspace(self) -> Dict[str, List[DocumentContract]]:
        """Build documents for every registered repository that has a scan manifest."""
        results: Dict[str, List[DocumentContract]] = {}
        for repo in self._repo_repository.list():
            if repo.enabled and self._manifest_store.exists(repo.name):
                try:
                    results[repo.name] = self.build_repository(repo.name)
                except (RepositoryNotFoundError, ManifestError, DocumentBuildError):
                    pass
        return results

    def list_documents(self, repo_name: str) -> List[DocumentContract]:
        """Return all documents for *repo_name*. Requires a prior build."""
        if not self._document_store.exists(repo_name):
            raise DocumentBuildError(
                f"No documents for \'{repo_name}\'. Run \'praxis document build {repo_name}\' first."
            )
        return self._document_store.load(repo_name)

    def show_document(self, repo_name: str, path: str) -> DocumentContract:
        """Return the document for a specific file path within *repo_name*."""
        documents = self.list_documents(repo_name)
        # Normalize path separators for comparison
        norm = path.replace("\\", "/")
        for doc in documents:
            if doc.path == norm:
                return doc
        raise DocumentBuildError(
            f"No document found for path \'{path}\' in repository \'{repo_name}\'."
        )

    def refresh_repository(self, repo_name: str) -> List[DocumentContract]:
        """Re-build the document IR from the current scan manifest."""
        return self.build_repository(repo_name)

    def get_build_status(self) -> List[Dict]:
        """Return document build status for every registered repository."""
        status = []
        for repo in self._repo_repository.list():
            built = self._document_store.exists(repo.name)
            entry: Dict = {
                "name": repo.name,
                "built": built,
                "enabled": repo.enabled,
                "scanned": self._manifest_store.exists(repo.name),
            }
            if built:
                try:
                    docs = self._document_store.load(repo.name)
                    entry["document_count"] = len(docs)
                except DocumentBuildError:
                    entry["document_count"] = None
            status.append(entry)
        return status
