"""
ScannerService — orchestrates scanning at the workspace level.
All scanning operations are isolated here; commands are thin adapters.
"""
from pathlib import Path
from typing import Dict, List

from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.scanner.manifest import ManifestStore
from surfaces.cli.runtime.scanner.scanner import RepositoryScanner
from surfaces.cli.runtime.contracts.scan_manifest_contract import ScanManifestContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError,
    RepositoryScanError,
    ManifestError,
)


class ScannerService:
    def __init__(
        self,
        repo_repository: RepositoryRepository,
        manifest_store: ManifestStore,
    ) -> None:
        self._repo_repository = repo_repository
        self._manifest_store = manifest_store
        self._scanner = RepositoryScanner()

    def scan(self, workspace: str = None):
        """Scan all enabled repositories and return aggregated result (backward compatibility)."""
        from types import SimpleNamespace
        results = self.scan_workspace()
        all_files = []
        for manifest in results.values():
            all_files.extend(manifest.files)
        return SimpleNamespace(files=all_files)

    # ── primary operations ────────────────────────────────────────────────
    def scan_repository(self, repo_name: str) -> ScanManifestContract:
        """Scan a registered repository and persist the manifest."""
        if not self._repo_repository.exists(repo_name):
            raise RepositoryNotFoundError(
                f"Repository \'{repo_name}\' is not registered."
            )
        contract = self._repo_repository.load(repo_name)
        if not contract.enabled:
            raise RepositoryScanError(
                f"Repository \'{repo_name}\' is disabled. Enable it first."
            )
        manifest = self._scanner.scan(Path(contract.path), repo_name)
        self._manifest_store.save(manifest)
        return manifest

    def scan_workspace(self) -> Dict[str, ScanManifestContract]:
        """Scan all enabled registered repositories. Failed repos are skipped."""
        results: Dict[str, ScanManifestContract] = {}
        for repo in self._repo_repository.list():
            if repo.enabled:
                try:
                    results[repo.name] = self.scan_repository(repo.name)
                except (RepositoryScanError, RepositoryNotFoundError):
                    pass
        return results

    def load_manifest(self, repo_name: str) -> ScanManifestContract:
        """Load the most recent persisted manifest for a repository."""
        if not self._manifest_store.exists(repo_name):
            raise ManifestError(
                f"No manifest for \'{repo_name}\'. Run \'praxis scan repository {repo_name}\' first."
            )
        return self._manifest_store.load(repo_name)

    def get_scan_status(self) -> List[Dict]:
        """Return scan status for every registered repository."""
        status = []
        for repo in self._repo_repository.list():
            scanned = self._manifest_store.exists(repo.name)
            entry = {
                "name": repo.name,
                "scanned": scanned,
                "enabled": repo.enabled,
                "status": repo.status,
                "last_sync": repo.last_sync,
            }
            if scanned:
                try:
                    m = self._manifest_store.load(repo.name)
                    entry["files"] = m.total_files
                    entry["generated_at"] = m.generated_at
                except ManifestError:
                    entry["files"] = None
                    entry["generated_at"] = None
            status.append(entry)
        return status

    def detect_changes(self, repo_name: str) -> Dict:
        """
        Compare the stored manifest with the current repository state.
        Returns a change summary: added, removed, modified, unchanged.
        Persists the refreshed manifest.
        """
        old = self.load_manifest(repo_name)   # may raise ManifestError
        new = self.scan_repository(repo_name)  # also saves new manifest

        old_map = {f.path: f.sha256 for f in old.files}
        new_map = {f.path: f.sha256 for f in new.files}

        added   = [p for p in new_map if p not in old_map]
        removed = [p for p in old_map if p not in new_map]
        modified = [
            p for p in new_map
            if p in old_map and new_map[p] != old_map[p]
        ]
        unchanged = len(new_map) - len(added) - len(modified)

        return {
            "added": added,
            "removed": removed,
            "modified": modified,
            "unchanged": unchanged,
        }
