"""Test isolation for praxis-cli (added for the S-A harvest, not in the donor).

The donor's `is_workspace_locked()` reads `Path.cwd() / ".praxis" / "config.toml"`
directly (it is not patched by the workspace tests). When one test writes a
project-local config into the shared process cwd, later tests inherit a spurious
"workspace locked by organization policy" state and fail. Neutralize that
cross-test leak by removing any project-local config from cwd before each test.
"""
import shutil
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolate_project_local_config():
    stray = Path.cwd() / ".praxis"
    if stray.exists():
        shutil.rmtree(stray, ignore_errors=True)
    yield


@pytest.fixture(autouse=True)
def _isolate_cloud_config(tmp_path, monkeypatch):
    """Point the persisted cloud session (~/.praxis/cloud.json) at a per-test tmp
    path so no test reads or writes the developer's real logged-in session."""
    monkeypatch.setenv("PRAXIS_CLOUD_CONFIG", str(tmp_path / "cloud.json"))
    yield
