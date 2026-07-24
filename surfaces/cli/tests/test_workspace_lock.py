"""Regression: `is_workspace_locked` must not treat the always-present
`workspace = "..."` active-workspace pointer as a lock (donor prefix-match bug), and
`get_active_workspace` must read the `workspace` key, not latch onto `workspace_locked`.
"""
from surfaces.cli.services.workspace_service import WorkspaceService


class _Cfg:
    def load(self):
        return {}

    def save(self, data):
        pass


def _svc():
    return WorkspaceService(_Cfg(), workspace_repo=None)


def _write(tmp_path, monkeypatch, body):
    for var in ("PRAXIS_WORKSPACE", "PRAXIS_WORKSPACE_LOCKED"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".praxis").mkdir()
    (tmp_path / ".praxis" / "config.toml").write_text(body, encoding="utf-8")


def test_active_workspace_pointer_does_not_lock(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, 'workspace = "myproj"\n')
    assert _svc().is_workspace_locked() is False  # was True for every initialized project


def test_explicit_locked_key_locks(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, 'workspace = "myproj"\nworkspace_locked = true\n')
    assert _svc().is_workspace_locked() is True


def test_active_workspace_not_confused_by_locked_key(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, 'workspace_locked = false\nworkspace = "myproj"\n')
    assert _svc().get_active_workspace() == "myproj"
