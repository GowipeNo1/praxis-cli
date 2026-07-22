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
