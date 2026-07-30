"""Auto-sync pre-push hook installer (praxis push)."""
import os
import shutil
import subprocess
import time

import pytest

from surfaces.cli.services.autosync_service import (
    install_pre_push_hook as _install_pre_push_hook,
    HOOK_MARKER as _HOOK_MARKER,
)


def _mk_git(tmp_path):
    (tmp_path / ".git" / "hooks").mkdir(parents=True)
    return tmp_path


def test_installs_failopen_hook(tmp_path):
    status = _install_pre_push_hook(_mk_git(tmp_path))
    assert status == "enabled"
    text = (tmp_path / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8")
    assert _HOOK_MARKER in text
    assert "praxis build" in text and "praxis push" in text
    assert text.startswith("#!/bin/sh")
    assert "exit 0" in text            # fail-open — never blocks the git push
    assert "PRAXIS_AUTOSYNC=1" in text  # re-entry guard


def test_idempotent(tmp_path):
    _mk_git(tmp_path)
    assert _install_pre_push_hook(tmp_path) == "enabled"
    assert _install_pre_push_hook(tmp_path) == "already enabled"


def test_preserves_existing_hook(tmp_path):
    _mk_git(tmp_path)
    hook = tmp_path / ".git" / "hooks" / "pre-push"
    hook.write_text("#!/bin/sh\necho existing\n", encoding="utf-8")
    assert _install_pre_push_hook(tmp_path) == "enabled"
    text = hook.read_text(encoding="utf-8")
    assert "echo existing" in text and _HOOK_MARKER in text  # appended, not clobbered


def test_none_outside_git_repo(tmp_path):
    assert _install_pre_push_hook(tmp_path) is None


class TestTheHookCannotHangAPush:
    """'Fail-open' was only ever tested as `exit 0` — the exit *status*. It said
    nothing about duration, and that is the gap that shipped: an unbounded
    `praxis build` (which grew past 7 minutes on the praxis repo) held every
    `git push` open with all output sent to /dev/null, so two sessions
    diagnosed it as a dead network. A hook that never returns blocks the push
    just as surely as one that exits non-zero.
    """

    def test_the_generated_hook_bounds_the_sync(self, tmp_path):
        sh = shutil.which("sh") or shutil.which("bash")
        if not sh:
            pytest.skip("no POSIX shell available to execute the hook")

        _install_pre_push_hook(_mk_git(tmp_path))

        # A `praxis` that never finishes — the real failure mode, not a mock of it.
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "praxis").write_text("#!/bin/sh\nsleep 60\n", encoding="utf-8")
        os.chmod(bin_dir / "praxis", 0o755)

        env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
               "PRAXIS_AUTOSYNC_TIMEOUT": "2"}
        started = time.monotonic()
        result = subprocess.run([sh, str(tmp_path / ".git" / "hooks" / "pre-push")],
                                capture_output=True, text=True, env=env, timeout=40)
        elapsed = time.monotonic() - started

        assert elapsed < 20, f"the hook held the push for {elapsed:.0f}s — it can hang a push"
        assert result.returncode == 0, "and it must still fail open"

    def test_the_bound_is_tunable_without_editing_the_hook(self, tmp_path):
        _install_pre_push_hook(_mk_git(tmp_path))
        text = (tmp_path / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8")
        assert "PRAXIS_AUTOSYNC_TIMEOUT" in text

    def test_an_already_installed_unbounded_hook_is_upgraded(self, tmp_path):
        """Every machine that ran `praxis push` before this fix carries the
        hanging version. `already enabled` would leave them all broken, since
        the marker is present — so a stale block is replaced, not skipped."""
        _mk_git(tmp_path)
        hook = tmp_path / ".git" / "hooks" / "pre-push"
        hook.write_text(
            "#!/bin/sh\n"
            f"{_HOOK_MARKER} — keep the Company Brain synced on every git push.\n"
            "PRAXIS_AUTOSYNC=1 praxis build >/dev/null 2>&1\n"
            "exit 0\n", encoding="utf-8")

        assert _install_pre_push_hook(tmp_path) == "upgraded"
        text = hook.read_text(encoding="utf-8")
        assert "PRAXIS_AUTOSYNC_TIMEOUT" in text
        assert text.count(_HOOK_MARKER) == 1, "upgrade must replace the block, not append a second"

    def test_a_users_own_hook_survives_the_upgrade(self, tmp_path):
        _mk_git(tmp_path)
        hook = tmp_path / ".git" / "hooks" / "pre-push"
        hook.write_text(
            "#!/bin/sh\necho mine\n"
            f"{_HOOK_MARKER} — old block\n"
            "PRAXIS_AUTOSYNC=1 praxis build >/dev/null 2>&1\n"
            "exit 0\n", encoding="utf-8")
        assert _install_pre_push_hook(tmp_path) == "upgraded"
        text = hook.read_text(encoding="utf-8")
        assert "echo mine" in text
        assert "PRAXIS_AUTOSYNC_TIMEOUT" in text

    def test_a_current_hook_is_left_alone(self, tmp_path):
        _mk_git(tmp_path)
        assert _install_pre_push_hook(tmp_path) == "enabled"
        assert _install_pre_push_hook(tmp_path) == "already enabled"

    def test_sync_is_skipped_rather_than_unbounded_when_timeout_is_missing(self, tmp_path):
        """macOS ships no `timeout`. Skipping the sync there is the right trade:
        the sync is a convenience, never finishing is not."""
        _install_pre_push_hook(_mk_git(tmp_path))
        text = (tmp_path / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8")
        assert "gtimeout" in text, "no fallback for platforms without `timeout`"
