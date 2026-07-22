"""
RepositoryService orchestrates repository lifecycle and validation.
It does not touch the filesystem directly — it delegates to
RepositoryRepository and GitProvider.
"""
import datetime
import uuid
from pathlib import Path
from typing import List, Optional

from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.git import GitProvider
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.core.errors import (
    RepositoryAlreadyExistsError,
    RepositoryNotFoundError,
    RepositoryValidationError,
    RepositoryNotGitError,
)


class RepositoryService:
    def __init__(self, repo_repository: RepositoryRepository):
        self._repo_repository = repo_repository

    # ── internal helpers ──────────────────────────────────────────────────
    def _now(self) -> str:
        return datetime.datetime.now(datetime.timezone.utc).isoformat()

    def _validate_path(self, path: str) -> Path:
        """Validate path exists, is readable, and contains .git."""
        resolved = Path(path).resolve()
        if not resolved.exists():
            raise RepositoryValidationError(
                f"Path does not exist: {path}"
            )
        if not resolved.is_dir():
            raise RepositoryValidationError(
                f"Path is not a directory: {path}"
            )
        git = GitProvider(str(resolved))
        if not git.is_git_repository():
            raise RepositoryNotGitError(
                f"No .git directory found at: {path}"
            )
        return resolved

    def _derive_name(self, resolved: Path) -> str:
        """Derive repository name from folder name."""
        return resolved.name

    # ── public API ────────────────────────────────────────────────────────
    def add_repository(
        self, path: str, name: Optional[str] = None
    ) -> RepositoryContract:
        """Register a Git repository to the current workspace."""
        resolved = self._validate_path(path)

        # Duplicate path check
        if self._repo_repository.exists_by_path(str(resolved)):
            raise RepositoryAlreadyExistsError(
                f"Repository at '{path}' is already registered."
            )

        repo_name = (name or self._derive_name(resolved)).lower()

        # Duplicate name check
        if self._repo_repository.exists(repo_name):
            raise RepositoryAlreadyExistsError(
                f"A repository named '{repo_name}' is already registered."
            )

        git = GitProvider(str(resolved))
        branch = git.current_branch()
        status_raw = git.repository_status()
        mapped_status = "detached" if status_raw == "detached" else (
            "dirty" if status_raw == "dirty" else "healthy"
        )

        contract = RepositoryContract(
            id=str(uuid.uuid4()),
            name=repo_name,
            path=str(resolved),
            branch=branch,
            remote=git.remote_url(),
            registered_at=self._now(),
            last_sync=self._now(),
            status=mapped_status,
            default_branch=git.default_branch(),
            commit=git.current_commit(),
        )

        self._repo_repository.register(contract)
        return contract

    def remove_repository(self, name: str) -> None:
        """Unregister a repository from the workspace."""
        if not self._repo_repository.exists(name):
            raise RepositoryNotFoundError(
                f"Repository '{name}' is not registered."
            )
        self._repo_repository.unregister(name)

    def list_repositories(self) -> List[RepositoryContract]:
        return self._repo_repository.list()

    def show_repository(self, name: str) -> RepositoryContract:
        if not self._repo_repository.exists(name):
            raise RepositoryNotFoundError(
                f"Repository '{name}' is not registered."
            )
        return self._repo_repository.load(name)

    def sync_repository(self, name: str) -> RepositoryContract:
        """Re-read live git metadata and update the stored record."""
        contract = self.show_repository(name)
        resolved = Path(contract.path)

        if not resolved.exists():
            contract.status = "missing"
            contract.last_sync = self._now()
            self._repo_repository.save(contract)
            return contract

        git = GitProvider(str(resolved))
        branch = git.current_branch()
        status_raw = git.repository_status()
        contract.branch = branch
        contract.commit = git.current_commit()
        contract.remote = git.remote_url()
        contract.status = (
            "detached" if status_raw == "detached" else
            "dirty" if status_raw == "dirty" else
            "disabled" if not contract.enabled else "healthy"
        )
        contract.last_sync = self._now()
        self._repo_repository.save(contract)
        return contract

    def enable_repository(self, name: str) -> None:
        contract = self.show_repository(name)
        contract.enabled = True
        if contract.status == "disabled":
            contract.status = "healthy"
        self._repo_repository.save(contract)

    def disable_repository(self, name: str) -> None:
        contract = self.show_repository(name)
        contract.enabled = False
        contract.status = "disabled"
        self._repo_repository.save(contract)

    def discover_and_register_repositories(self, root_path: str) -> List[RepositoryContract]:
        """Recursively find all git repositories under root_path and register them.
        
        Skips common development/build/vendor directories to avoid clutter.
        """
        root = Path(root_path).resolve()
        added = []
        ignored_names = {
            ".praxis", "node_modules", ".git", "venv", ".venv", "env", ".env",
            "build", "dist", "target", "bin", "obj", "vendor"
        }

        # Check if the root itself is a git repository
        git = GitProvider(str(root))
        if git.is_git_repository():
            try:
                added.append(self.add_repository(str(root)))
            except RepositoryAlreadyExistsError:
                pass

        # Now search subdirectories recursively
        try:
            for p in root.rglob("*"):
                # Avoid permission errors or other FS issues
                try:
                    if p.is_dir() and p.name == ".git":
                        repo_path = p.parent
                        # Skip if any parent part of repo_path relative to root is ignored
                        rel = repo_path.relative_to(root)
                        if any(part in ignored_names for part in rel.parts[:-1]):
                            continue
                        if repo_path == root:
                            continue
                        try:
                            added.append(self.add_repository(str(repo_path)))
                        except RepositoryAlreadyExistsError:
                            pass
                except (PermissionError, FileNotFoundError, OSError):
                    continue
        except (PermissionError, OSError):
            pass

        return added

