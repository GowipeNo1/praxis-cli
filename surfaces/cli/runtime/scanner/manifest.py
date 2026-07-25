"""
ManifestStore — persists and retrieves ScanManifestContract objects as JSON.
One file per repository, stored at:
    <workspace>/repositories/scanner/<repo_name>.json
"""
from surfaces.cli.core.paths import flatten_repo_slug
import json
from pathlib import Path

from surfaces.cli.runtime.contracts.scan_manifest_contract import ScanManifestContract
from surfaces.cli.core.errors import ManifestError


class ManifestStore:
    def __init__(self, scanner_dir: Path):
        self.scanner_dir = scanner_dir

    # ── path helper ───────────────────────────────────────────────────────
    def _path(self, repo_name: str) -> Path:
        return self.scanner_dir / f"{flatten_repo_slug(repo_name)}.json"

    # ── public API ────────────────────────────────────────────────────────
    def exists(self, repo_name: str) -> bool:
        return self._path(repo_name).exists()

    def save(self, manifest: ScanManifestContract) -> None:
        self.scanner_dir.mkdir(parents=True, exist_ok=True)
        target = self._path(manifest.repository)
        try:
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(manifest.to_dict(), fh, indent=2)
        except (IOError, OSError) as exc:
            raise ManifestError(f"Failed to save manifest: {exc}")

    def load(self, repo_name: str) -> ScanManifestContract:
        target = self._path(repo_name)
        if not target.exists():
            raise ManifestError(
                f"No manifest found for \'{repo_name}\'. Run \'praxis scan repository {repo_name}\' first."
            )
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ManifestError(f"Corrupted manifest for \'{repo_name}\': {exc}")
        except (IOError, OSError) as exc:
            raise ManifestError(f"Failed to read manifest: {exc}")
        return ScanManifestContract.from_dict(data)

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError) as exc:
                raise ManifestError(f"Failed to delete manifest: {exc}")
