import datetime
import re
from typing import Dict, Any, List, Optional
from surfaces.cli.core.interfaces import ConfigurationProvider
from surfaces.cli.core.workspace import WorkspaceRepository
from surfaces.cli.contracts.workspace_contract import WorkspaceContract
from surfaces.cli.core.errors import (
    WorkspaceValidationError,
    WorkspaceAlreadyExistsError,
    WorkspaceNotFoundError,
    WorkspaceActiveError
)

class WorkspaceService:
    RESERVED_NAMES = {"workspaces", "logs", "cache", "config"}

    def __init__(self, config_provider: ConfigurationProvider, workspace_repo: WorkspaceRepository):
        self._config_provider = config_provider
        self._workspace_repo = workspace_repo

    def validate_name(self, name: str) -> None:
        """Validate workspace name based on strict business rules."""
        if not name:
            raise WorkspaceValidationError("Workspace name cannot be empty.")
            
        name_len = len(name)
        if name_len < 3 or name_len > 64:
            raise WorkspaceValidationError(f"Workspace name must be between 3 and 64 characters (got {name_len}).")
            
        # Pattern check: alphanumeric, underscores, hyphens only (no spaces)
        if not re.match(r"^[a-zA-Z0-9_-]+$", name):
            raise WorkspaceValidationError("Workspace name must contain only alphanumeric characters, underscores, or hyphens (no spaces allowed).")
            
        lower_name = name.lower()
        if lower_name in self.RESERVED_NAMES:
            raise WorkspaceValidationError(f"Workspace name '{name}' is reserved and cannot be used.")

    def create_workspace(self, name: str, org: Optional[str] = None, scope: str = "personal") -> WorkspaceContract:
        """Create a new workspace with user-defined name and specified scope (personal vs org)."""
        self.validate_name(name)
        
        # Check uniqueness
        if self._workspace_repo.exists(name):
            raise WorkspaceAlreadyExistsError(f"Workspace with name '{name}' already exists.")
            
        if not org:
            try:
                from surfaces.cli.services.identity_service import IdentityService
                identity_svc = IdentityService(self._workspace_repo._base_dir)
                if identity_svc.exists():
                    identity = identity_svc.load()
                    org = identity.organization or ("praxis-ai" if scope == "org" else (identity.cloud_user_id or "personal"))
                else:
                    org = "praxis-ai" if scope == "org" else "personal"
            except Exception:
                org = "praxis-ai" if scope == "org" else "personal"

        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        contract = WorkspaceContract(
            id=name.lower(),
            name=name,
            organization=org,
            scope=scope,
            created_at=now,
            updated_at=now
        )
        
        self._workspace_repo.create(name, contract.to_dict())
        return contract

    def list_workspaces(self) -> List[str]:
        """List all workspace folders."""
        return self._workspace_repo.list()

    def get_active_workspace(self) -> str:
        """Retrieve active workspace name with priority:
        1. PRAXIS_WORKSPACE environment variable
        2. Local .praxis/config.toml in project directory
        3. Active workspace in global config
        """
        import os
        from pathlib import Path
        
        env_ws = os.environ.get("PRAXIS_WORKSPACE")
        if env_ws and env_ws.strip():
            return env_ws.strip().lower()

        # Check local .praxis/config.toml
        try:
            local_config = Path.cwd() / ".praxis" / "config.toml"
            if local_config.exists():
                text = local_config.read_text(encoding="utf-8")
                for line in text.splitlines():
                    key, sep, val = line.partition("=")
                    if sep and key.strip() == "workspace":  # exact key, not "workspace_locked"
                        val = val.strip().strip('"\'')
                        if val:
                            return val.lower()
        except Exception:
            pass

        config_data = self._config_provider.load()
        return config_data.get("active_workspace", "default")

    def is_workspace_locked(self) -> bool:
        """Check if workspace switching is locked by env var, project config, or organization policy."""
        import os
        from pathlib import Path

        if os.environ.get("PRAXIS_WORKSPACE") or os.environ.get("PRAXIS_WORKSPACE_LOCKED"):
            return True
            
        try:
            local_config = Path.cwd() / ".praxis" / "config.toml"
            if local_config.exists():
                text = local_config.read_text(encoding="utf-8")
                for line in text.splitlines():
                    key, sep, val = line.partition("=")
                    # Only an explicit `workspace_locked` key locks — NOT the always-present
                    # `workspace = "..."` active-workspace pointer that init writes.
                    if sep and key.strip() == "workspace_locked":
                        return val.strip().strip('"\'').lower() in ("true", "1", "yes")
        except Exception:
            pass

        config_data = self._config_provider.load()
        return bool(config_data.get("workspace_locked", False))

    def show_workspace(self, name: str) -> WorkspaceContract:
        """Retrieve metadata for a workspace name."""
        if not self._workspace_repo.exists(name):
            raise WorkspaceNotFoundError(f"Workspace '{name}' cannot be found.")
        data = self._workspace_repo.load_metadata(name)
        return WorkspaceContract.from_dict(data)

    def use_workspace(self, name: str) -> None:
        """Set a workspace as active in config."""
        if not self._workspace_repo.exists(name):
            raise WorkspaceNotFoundError(f"Workspace '{name}' cannot be found.")

        current = self.get_active_workspace()
        if self.is_workspace_locked() and name.lower() != current.lower():
            raise WorkspaceActiveError(
                f"Workspace switching is disabled. The workspace is fixed to '{current}' by organization policy."
            )

        config_data = self._config_provider.load()
        config_data["active_workspace"] = name.lower()
        self._config_provider.save(config_data)

    def rename_workspace(self, old_name: str, new_name: str) -> None:
        """Rename workspace on disk and in metadata."""
        self.validate_name(new_name)

        if self.is_workspace_locked():
            raise WorkspaceActiveError(
                "Workspace renaming is disabled by organization policy."
            )

        if not self._workspace_repo.exists(old_name):
            raise WorkspaceNotFoundError(f"Workspace '{old_name}' cannot be found.")

        if self._workspace_repo.exists(new_name) and old_name.lower() != new_name.lower():
            raise WorkspaceAlreadyExistsError(f"Workspace '{new_name}' already exists.")

        # Safety: Cannot rename active workspace
        active = self.get_active_workspace()
        if old_name.lower() == active.lower():
            raise WorkspaceActiveError(f"Cannot rename the currently active workspace '{old_name}'. Switch workspaces first.")

        # Load and update metadata name
        data = self._workspace_repo.load_metadata(old_name)
        contract = WorkspaceContract.from_dict(data)
        contract.name = new_name
        contract.updated_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

        # Rename on disk
        self._workspace_repo.rename(old_name, new_name)
        # Save updated metadata
        self._workspace_repo.save_metadata(new_name, contract.to_dict())

    def delete_workspace(self, name: str) -> None:
        """Delete workspace folder safely."""
        if self.is_workspace_locked():
            raise WorkspaceActiveError(
                "Workspace deletion is disabled by organization policy."
            )

        if not self._workspace_repo.exists(name):
            raise WorkspaceNotFoundError(f"Workspace '{name}' cannot be found.")

        # Safety check: Prevent deleting active workspace
        active = self.get_active_workspace()
        if name.lower() == active.lower():
            raise WorkspaceActiveError(f"Cannot delete the currently active workspace '{name}'. Switch workspaces first.")

        self._workspace_repo.delete(name)
