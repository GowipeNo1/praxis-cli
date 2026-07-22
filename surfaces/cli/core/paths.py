import os
import pathlib

def get_praxis_dir() -> pathlib.Path:
    """Get the platform-agnostic root .praxis directory."""
    home = pathlib.Path.home()
    return home / ".praxis"

def get_config_path() -> pathlib.Path:
    """Get the path to config.json."""
    return get_praxis_dir() / "config.json"

def get_log_dir() -> pathlib.Path:
    """Get the path to logs/."""
    d = get_praxis_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d

def get_cache_dir() -> pathlib.Path:
    """Get the path to cache/."""
    d = get_praxis_dir() / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d

def get_workspace_dir() -> pathlib.Path:
    """Get the path to legacy workspace/."""
    d = get_praxis_dir() / "workspace"
    d.mkdir(parents=True, exist_ok=True)
    return d

def get_workspaces_dir() -> pathlib.Path:
    """Get the path to workspaces/ directory containing isolated projects."""
    d = get_praxis_dir() / "workspaces"
    d.mkdir(parents=True, exist_ok=True)
    return d

