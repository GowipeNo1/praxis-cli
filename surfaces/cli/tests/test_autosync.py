"""Auto-sync pre-push hook installer (praxis push)."""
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
