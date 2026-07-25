import json
import shutil
import pathlib
from typing import Dict, Any, List, Optional
from surfaces.cli.core.paths import get_workspaces_dir
from surfaces.cli.core.errors import WorkspaceNotFoundError, ConfigurationError

class WorkspaceRepository:
    def __init__(self, workspaces_dir: Optional[pathlib.Path] = None):
        self.workspaces_dir = workspaces_dir or get_workspaces_dir()

    def get_workspace_path(self, name: str) -> pathlib.Path:
        return self.workspaces_dir / name.lower()

    def exists(self, name: str) -> bool:
        # Agree with list(): an orphan dir without workspace.json is not a
        # workspace, so create() heals it instead of raising AlreadyExists.
        return (self.get_workspace_path(name) / "workspace.json").exists()

    def create(self, name: str, metadata: Dict[str, Any]) -> None:
        """Create workspace directory structure and initialize workspace.json."""
        ws_path = self.get_workspace_path(name)
        subdirs = [
            "repositories",
            "company_brain",
            "embeddings",
            "graph",
            "sessions",
            "policies",
            "temp",
            "metadata"
        ]
        
        # Create directories
        for s in subdirs:
            (ws_path / s).mkdir(parents=True, exist_ok=True)
            
        # Write workspace.json metadata
        self.save_metadata(name, metadata)

    def load_metadata(self, name: str) -> Dict[str, Any]:
        """Load workspace metadata from workspace.json."""
        meta_file = self.get_workspace_path(name) / "workspace.json"
        if not meta_file.exists():
            raise WorkspaceNotFoundError(f"Workspace '{name}' metadata not found.")
            
        try:
            with open(meta_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise ConfigurationError(f"Corrupted workspace metadata for '{name}': {e}")
        except Exception as e:
            raise ConfigurationError(f"Failed to read workspace metadata for '{name}': {e}")

    def save_metadata(self, name: str, data: Dict[str, Any]) -> None:
        """Save workspace metadata to workspace.json."""
        ws_path = self.get_workspace_path(name)
        ws_path.mkdir(parents=True, exist_ok=True)
        meta_file = ws_path / "workspace.json"
        try:
            with open(meta_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            raise ConfigurationError(f"Failed to write workspace metadata for '{name}': {e}")

    def delete(self, name: str) -> None:
        """Delete workspace directory and all subfolders."""
        ws_path = self.get_workspace_path(name)
        if not ws_path.exists():
            raise WorkspaceNotFoundError(f"Workspace '{name}' does not exist.")
        try:
            shutil.rmtree(ws_path)
        except Exception as e:
            raise ConfigurationError(f"Failed to safely delete workspace directory '{name}': {e}")

    def rename(self, old_name: str, new_name: str) -> None:
        """Rename workspace folder."""
        old_path = self.get_workspace_path(old_name)
        new_path = self.get_workspace_path(new_name)
        if not old_path.exists():
            raise WorkspaceNotFoundError(f"Workspace '{old_name}' does not exist.")
        try:
            old_path.rename(new_path)
        except Exception as e:
            raise ConfigurationError(f"Failed to rename workspace folder from '{old_name}' to '{new_name}': {e}")

    def list(self) -> List[str]:
        """List all workspace names on disk."""
        if not self.workspaces_dir.exists():
            return []
        names = []
        for item in self.workspaces_dir.iterdir():
            if item.is_dir() and (item / "workspace.json").exists():
                names.append(item.name)
        return sorted(names)
