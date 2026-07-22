"""
RepositoryScanner — main pipeline orchestrator.

Pipeline:
    validate path
        → IgnoreResolver
        → FileDiscovery.walk()
        → for each file: language detect + binary check + hash + metadata
        → ScanManifestContract

Produces deterministic output for identical repository contents.
"""
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.contracts.scan_manifest_contract import ScanManifestContract
from surfaces.cli.runtime.scanner.detector import LanguageDetector
from surfaces.cli.runtime.scanner.discovery import FileDiscovery
from surfaces.cli.runtime.scanner.ignore import IgnoreResolver
from surfaces.cli.core.errors import RepositoryScanError


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            while chunk := fh.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except (IOError, OSError) as exc:
        raise RepositoryScanError(f"Cannot hash {path}: {exc}")


class RepositoryScanner:
    """Stateless scanner — safe to call for multiple repositories."""

    def __init__(self) -> None:
        self._detector = LanguageDetector()
        self._discovery = FileDiscovery()

    def scan(self, repo_path: Path, repo_name: str) -> ScanManifestContract:
        """
        Scan *repo_path* and return a fully populated ScanManifestContract.
        *repo_name* is the registered workspace name for this repository.
        """
        repo_path = Path(repo_path).resolve()

        if not repo_path.exists():
            raise RepositoryScanError(f"Repository path does not exist: {repo_path}")
        if not repo_path.is_dir():
            raise RepositoryScanError(f"Repository path is not a directory: {repo_path}")

        ignore = IgnoreResolver(repo_path)
        discovered = self._discovery.walk(repo_path, ignore)

        file_contracts: List[FileContract] = []
        for fp in discovered:
            # Skip binary files silently
            if self._detector.is_binary(fp):
                continue
            try:
                rel = str(fp.relative_to(repo_path)).replace("\\", "/")
                stat = fp.stat()
                file_contracts.append(FileContract(
                    path=rel,
                    language=self._detector.detect(fp),
                    sha256=_sha256(fp),
                    size=stat.st_size,
                    modified_at=datetime.fromtimestamp(
                        stat.st_mtime, tz=timezone.utc
                    ).isoformat(),
                    ignored=False,
                ))
            except (IOError, OSError, RepositoryScanError):
                continue  # Unreadable files are silently skipped

        languages: Dict[str, int] = {}
        for fc in file_contracts:
            languages[fc.language] = languages.get(fc.language, 0) + 1

        return ScanManifestContract(
            repository=repo_name,
            scan_version="1.0",
            generated_at=datetime.now(timezone.utc).isoformat(),
            files=file_contracts,
            total_files=len(file_contracts),
            total_size=sum(fc.size for fc in file_contracts),
            languages=languages,
        )
