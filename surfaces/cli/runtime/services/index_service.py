"""
IndexService — handles incremental indexing checks, compile reports, and index persistence.
Isolation boundary for CLI index commands.
"""
from surfaces.cli.core.paths import flatten_repo_slug
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.services.compiler_service import CompilerService
from surfaces.cli.runtime.index.manager import IndexManager
from surfaces.cli.runtime.index.contracts.index_contract import ManifestContract, IndexContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError,
    CompilerBuildError,
    IndexBuildError,
    ManifestError,
)


class IndexService:
    def __init__(
        self,
        repo_repository: RepositoryRepository,
        compiler_service: CompilerService,
        manager: IndexManager,
        indexes_dir: Path,
        workspace_name: str,
    ) -> None:
        self._repo_repository = repo_repository
        self._compiler_service = compiler_service
        self._manager = manager
        self._indexes_dir = indexes_dir
        self._workspace = workspace_name

    def _manifest_path(self, repo_name: str) -> Path:
        return self._indexes_dir / f"{flatten_repo_slug(repo_name)}_manifest.json"

    def _report_path(self, repo_name: str) -> Path:
        return self._indexes_dir / f"{flatten_repo_slug(repo_name)}_compile_report.json"

    def get_manifest(self, repo_name: str) -> ManifestContract:
        target = self._manifest_path(repo_name)
        if not target.exists():
            raise ManifestError(f"No index manifest for \'{repo_name}\'. Build the index first.")
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return ManifestContract.from_dict(data)
        except Exception as e:
            raise ManifestError(f"Failed to read manifest: {e}")

    def build_index(self, repo_name: str, force: bool = False) -> Tuple[Dict[str, Any], bool]:
        """
        Build all registered indexes. Skips build if compiled Knowledge IR checksum
        matches the existing index manifest checksum (Incremental Indexing).
        """
        if not self._repo_repository.exists(repo_name):
            raise RepositoryNotFoundError(f"Repository \'{repo_name}\' is not registered.")

        # Load current Knowledge IR
        if not self._compiler_service.exists(repo_name):
            raise CompilerBuildError(
                f"No compiled knowledge for \'{repo_name}\'. Run \'praxis compile build {repo_name}\' first."
            )

        # Retrieve knowledge paths and content to calculate checksum
        knowledge_path = self._compiler_service._path(repo_name)
        try:
            knowledge_bytes = knowledge_path.read_bytes()
        except Exception as e:
            raise IndexBuildError(f"Failed to read knowledge file: {e}")
        current_checksum = hashlib.sha256(knowledge_bytes).hexdigest()

        # Check incremental skip conditions
        manifest_file = self._manifest_path(repo_name)
        if not force and manifest_file.exists():
            try:
                existing_manifest = self.get_manifest(repo_name)
                if existing_manifest.source_checksum == current_checksum:
                    # Incremental skip!
                    return {"status": "skipped", "reason": "checksum matches"}, False
            except Exception:
                pass  # Fallback to force rebuild if manifest corrupt

        # Perform Compilation/Index build
        t0 = time.perf_counter()
        entities, claims, relationships = self._compiler_service.load_knowledge(repo_name)
        
        self._indexes_dir.mkdir(parents=True, exist_ok=True)
        provider_summaries = self._manager.build_all(
            repo_name, self._workspace, entities, claims, relationships
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)

        # Build Manifest
        manifest = ManifestContract(
            repository=repo_name,
            schema_version="1.0",
            compiler_version="1.0",
            knowledge_version="1.0",
            source_checksum=current_checksum,
            compiled_at=datetime.now(timezone.utc).isoformat(),
            duration_ms=duration_ms,
            statistics={
                "entity_count": len(entities),
                "claim_count": len(claims),
                "relationship_count": len(relationships),
                "indexed_providers": self._manager.providers(),
            },
        )

        try:
            with open(manifest_file, "w", encoding="utf-8") as fh:
                json.dump(manifest.to_dict(), fh, indent=2)
        except Exception as e:
            raise IndexBuildError(f"Failed to write manifest: {e}")

        # Build compile_report.json
        report_file = self._report_path(repo_name)
        report = {
            "repository": repo_name,
            "compiled_at": manifest.compiled_at,
            "duration_ms": duration_ms,
            "statistics": manifest.statistics,
            "warnings": 0,
            "errors": 0,
        }
        try:
            with open(report_file, "w", encoding="utf-8") as fh:
                json.dump(report, fh, indent=2)
        except Exception:
            pass

        return provider_summaries, True

    def build_workspace(self) -> Dict[str, Dict[str, Any]]:
        results = {}
        for repo in self._repo_repository.list():
            if repo.enabled and self._compiler_service.exists(repo.name):
                try:
                    summary, built = self.build_index(repo.name)
                    results[repo.name] = summary
                except Exception:
                    pass
        return results

    def refresh_index(self, repo_name: str) -> Dict[str, Any]:
        """Force index update ignoring cache."""
        summary, _ = self.build_index(repo_name, force=True)
        return summary

    def delete_index(self, repo_name: str) -> None:
        self._manager.delete_all(repo_name)
        
        manifest_file = self._manifest_path(repo_name)
        if manifest_file.exists():
            manifest_file.unlink()

        report_file = self._report_path(repo_name)
        if report_file.exists():
            report_file.unlink()

    def get_index_status(self) -> List[Dict[str, Any]]:
        status = []
        for repo in self._repo_repository.list():
            indexed = self._manifest_path(repo.name).exists()
            entry = {
                "name": repo.name,
                "enabled": repo.enabled,
                "compiled": self._compiler_service.exists(repo.name),
                "indexed": indexed,
            }
            if indexed:
                try:
                    m = self.get_manifest(repo.name)
                    entry["compiled_at"] = m.compiled_at
                    entry["statistics"] = m.statistics
                except Exception:
                    pass
            status.append(entry)
        return status
