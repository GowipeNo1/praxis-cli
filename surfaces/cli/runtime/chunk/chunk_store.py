"""
ChunkStore — persists and retrieves ChunkContract lists per repository.
Storage layout: <workspace>/repositories/chunks/<repo_name>.json
"""
from surfaces.cli.core.paths import flatten_repo_slug
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.core.errors import ChunkBuildError


class ChunkStore:
    def __init__(self, chunks_dir: Path) -> None:
        self.chunks_dir = chunks_dir

    def _path(self, repo_name: str) -> Path:
        return self.chunks_dir / f"{flatten_repo_slug(repo_name)}.json"

    def exists(self, repo_name: str) -> bool:
        return self._path(repo_name).exists()

    def save(self, repo_name: str, chunks: List[ChunkContract]) -> None:
        self.chunks_dir.mkdir(parents=True, exist_ok=True)
        target = self._path(repo_name)
        payload = {
            "repository": repo_name,
            "chunk_count": len(chunks),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "chunks": [c.to_dict() for c in chunks],
        }
        try:
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
        except (IOError, OSError) as exc:
            raise ChunkBuildError(f"Failed to save chunks for \'{repo_name}\': {exc}")

    def load(self, repo_name: str) -> List[ChunkContract]:
        target = self._path(repo_name)
        if not target.exists():
            raise ChunkBuildError(
                f"No chunks for \'{repo_name}\'. Run \'praxis chunk build {repo_name}\' first."
            )
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ChunkBuildError(f"Corrupted chunk store for \'{repo_name}\': {exc}")
        except (IOError, OSError) as exc:
            raise ChunkBuildError(f"Failed to read chunks for \'{repo_name}\': {exc}")
        return [ChunkContract.from_dict(c) for c in data.get("chunks", [])]

    def delete(self, repo_name: str) -> None:
        target = self._path(repo_name)
        if target.exists():
            try:
                target.unlink()
            except (IOError, OSError) as exc:
                raise ChunkBuildError(f"Failed to delete chunks: {exc}")
