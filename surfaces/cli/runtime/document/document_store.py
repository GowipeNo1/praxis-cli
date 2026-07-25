"""
DocumentStore — persists and retrieves DocumentContract lists per repository.
Storage layout: <workspace>/repositories/documents/<repo_name>.json
"""
from surfaces.cli.core.paths import flatten_repo_slug
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.core.errors import DocumentBuildError


class DocumentStore:
    def __init__(self, documents_dir: Path) -> None:
        self.documents_dir = documents_dir

    def _path(self, repo_name: str) -> Path:
        return self.documents_dir / f"{flatten_repo_slug(repo_name)}.json"

    def exists(self, repo_name: str) -> bool:
        return self._path(repo_name).exists()

    def save(self, repo_name: str, documents: List[DocumentContract]) -> None:
        self.documents_dir.mkdir(parents=True, exist_ok=True)
        target = self._path(repo_name)
        payload = {
            "repository": repo_name,
            "document_count": len(documents),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "documents": [d.to_dict() for d in documents],
        }
        try:
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, default=str)
        except (IOError, OSError) as exc:
            raise DocumentBuildError(f"Failed to save documents for \'{repo_name}\': {exc}")

    def load(self, repo_name: str) -> List[DocumentContract]:
        target = self._path(repo_name)
        if not target.exists():
            raise DocumentBuildError(
                f"No documents for \'{repo_name}\'. Run \'praxis document build {repo_name}\' first."
            )
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise DocumentBuildError(f"Corrupted document store for \'{repo_name}\': {exc}")
        except (IOError, OSError) as exc:
            raise DocumentBuildError(f"Failed to read documents for \'{repo_name}\': {exc}")
        return [DocumentContract.from_dict(d) for d in data.get("documents", [])]

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError) as exc:
                raise DocumentBuildError(f"Failed to delete documents: {exc}")
