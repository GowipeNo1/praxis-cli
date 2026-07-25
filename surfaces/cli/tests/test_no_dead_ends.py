"""S-R6 — no dead ends, no false success.

Every terminal state must name a real next step, and no command may report
success for work it did not do. Findings 2, 7, 21, 27, 33, 34, 36, 46.

The gate: each fixed path names a command that EXISTS, and nothing prints a
green success line over a no-op.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from typer.testing import CliRunner

from surfaces.cli.app import app, container
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.contracts.brain_manifest_contract import RepositorySource
from surfaces.cli.runtime.contracts.entity_contract import EntityContract

runner = CliRunner()

CLI_SRC = Path(__file__).resolve().parents[1] / "commands"


def _entity() -> EntityContract:
    return EntityContract(
        id="e1", name="AuthService", kind="Class", repository="local/x",
        document="src/auth.py", chunk="c1", evidence_id="ev1", metadata={},
    )


# ── rebuild: findings 2 + 21 ──────────────────────────────────────────────────

def test_rebuild_does_not_report_success_when_nothing_compiled(tmp_path, monkeypatch):
    """`sync.callback` was a dead AttributeError → silent fallback → false '✓ rebuilt'."""
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    monkeypatch.setattr(
        "surfaces.cli.commands.skills.compile_registered_repos",
        lambda _svc: ([], [], [], []),
    )
    result = runner.invoke(app, ["rebuild", "--yes"])
    assert result.exit_code != 0, result.output
    assert "rebuilt" not in result.output, "reported success over a no-op"


def test_rebuild_reports_success_when_it_actually_compiled(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    monkeypatch.setattr(
        "surfaces.cli.commands.skills.compile_registered_repos",
        lambda _svc: ([_entity()], [], [], [RepositorySource(id="local/x", source_commit="")]),
    )
    result = runner.invoke(app, ["rebuild", "--yes"])
    assert result.exit_code == 0, result.output
    assert "rebuilt" in result.output


def test_rebuild_has_no_mock_import_in_production_path():
    src = (CLI_SRC / "rebuild.py").read_text(encoding="utf-8")
    assert "MagicMock" not in src, "unittest.mock in a production command path"
    assert "sync.callback" not in src, "sync.callback is a dead AttributeError"


# ── empty listings: finding 7 ─────────────────────────────────────────────────

def test_repo_list_empty_names_repo_add(monkeypatch):
    monkeypatch.setattr(
        "surfaces.cli.commands.repo.container.get_repository_service",
        lambda: SimpleNamespace(list_repositories=lambda: []),
    )
    result = runner.invoke(app, ["repo", "list"])
    assert result.exit_code == 0, result.output
    assert "repo add" in result.output


def test_workspace_exists_agrees_with_list(tmp_path):
    """An orphan dir with no workspace.json is not a workspace `list()` reports."""
    from surfaces.cli.core.workspace import WorkspaceRepository

    repo = WorkspaceRepository(workspaces_dir=tmp_path)
    (tmp_path / "orphan").mkdir()
    assert not repo.exists("orphan"), "exists() disagreed with list()"
    assert "orphan" not in repo.list()


# ── status: finding 27 ────────────────────────────────────────────────────────

def test_status_does_not_call_a_zero_entity_brain_healthy(tmp_path, monkeypatch):
    brain = tmp_path / "brain"
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain))
    write_artifact(
        brain, workspace_id="ws", workspace_name="ws",
        repositories=[], entities=[], claims=[], relationships=[],
    )
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 0, result.output
    assert "0 entities" in result.output
    assert "praxis doctor" in result.output, "no next step on an empty brain"


# ── connect: finding 33 ───────────────────────────────────────────────────────

def test_connect_no_tool_detected_points_at_manual_config(monkeypatch):
    result_obj = SimpleNamespace(
        action="skipped", display_name="Claude Code", detail="not found",
        to_dict=lambda: {"action": "skipped"},
    )

    class _FakeSvc:
        def targets(self):
            return [SimpleNamespace(id="claude")]

        def connect(self, *a, **k):
            return result_obj

    monkeypatch.setattr(
        "surfaces.cli.services.connect_service.ConnectService", _FakeSvc
    )
    monkeypatch.setattr(
        "surfaces.cli.services.cloud_client.load_cloud_config", lambda: {}
    )
    result = runner.invoke(app, ["connect"])
    assert result.exit_code == 0, result.output
    assert "antigravity-mcp.md" in result.output


# ── build with no repos: finding 34 ───────────────────────────────────────────

def test_build_no_repos_next_is_repo_add_not_push(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    monkeypatch.setattr(
        "surfaces.cli.commands.skills.compile_registered_repos",
        lambda _svc: ([], [], [], []),
    )
    monkeypatch.setattr(
        "surfaces.cli.commands.build.container.get_repository_service",
        lambda: SimpleNamespace(list_repositories=lambda: []),
    )
    result = runner.invoke(app, ["build"])
    assert result.exit_code == 0, result.output
    assert "praxis repo add" in result.output
    assert "Next: praxis push" not in result.output, "invited pushing an empty brain"


# ── init next-steps: findings 36 + 46 ─────────────────────────────────────────

def test_init_next_names_build_not_sync_and_has_no_typo(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "surfaces.cli.commands.init.container.get_repository_service",
        lambda: SimpleNamespace(discover_and_register_repositories=lambda _p: []),
    )
    result = runner.invoke(app, ["init", "--path", str(tmp_path), "--force"])
    assert result.exit_code == 0, result.output
    next_block = result.output.split("Next:", 1)[-1]
    assert "praxis build" in next_block
    assert "praxis sync" not in next_block, "init contradicts every other surface"
    assert '"...."' not in result.output, "four-dot typo in the headline block"
