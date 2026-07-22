"""
RepositoryRepository owns all filesystem access for repository metadata.
Metadata is stored in a single JSON registry file per workspace.
"""
import json
from pathlib import Path
from typing import Dict, Any, List, Optional

from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError,
    ConfigurationError,
)


class RepositoryRepository:
    def __init__(self, repositories_dir: Path):
        self.repositories_dir = repositories_dir
        self.metadata_file = repositories_dir / "metadata.json"

    # ── internal ──────────────────────────────────────────────────────────
    def _load_all(self) -> Dict[str, Any]:
        if not self.metadata_file.exists():
            return {}
        try:
            with open(self.metadata_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise ConfigurationError(
                f"Corrupted repository registry: {e}"
            )
        except Exception as e:
            raise ConfigurationError(
                f"Failed to read repository registry: {e}"
            )

    def _save_all(self, data: Dict[str, Any]) -> None:
        self.repositories_dir.mkdir(parents=True, exist_ok=True)
        try:
            with open(self.metadata_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            raise ConfigurationError(
                f"Failed to write repository registry: {e}"
            )

    # ── public API ────────────────────────────────────────────────────────
    def exists(self, name: str) -> bool:
        return name.lower() in self._load_all()

    def exists_by_path(self, path: str) -> bool:
        all_repos = self._load_all()
        normalized = str(Path(path).resolve())
        return any(
            str(Path(r.get("path", "")).resolve()) == normalized
            for r in all_repos.values()
        )

    def register(self, contract: RepositoryContract) -> None:
        data = self._load_all()
        data[contract.name.lower()] = contract.to_dict()
        self._save_all(data)

    def unregister(self, name: str) -> None:
        data = self._load_all()
        key = name.lower()
        if key not in data:
            raise RepositoryNotFoundError(
                f"Repository '{name}' is not registered."
            )
        del data[key]
        self._save_all(data)

    def load(self, name: str) -> RepositoryContract:
        data = self._load_all()
        key = name.lower()
        if key not in data:
            raise RepositoryNotFoundError(
                f"Repository '{name}' is not registered."
            )
        return RepositoryContract.from_dict(data[key])

    def save(self, contract: RepositoryContract) -> None:
        data = self._load_all()
        data[contract.name.lower()] = contract.to_dict()
        self._save_all(data)

    def list(self) -> List[RepositoryContract]:
        all_repos = self._load_all()
        return [RepositoryContract.from_dict(v) for v in all_repos.values()]
