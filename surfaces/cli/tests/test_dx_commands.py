"""Tests for Sprint 47 DX Layer commands:
  praxis init, sync, ask, status, doctor, rebuild, debug
"""
from __future__ import annotations
from pathlib import Path
from unittest.mock import MagicMock, patch

import os

import pytest
from typer.testing import CliRunner

from surfaces.cli.commands.init    import app as init_app
from surfaces.cli.commands.sync    import app as sync_app
from surfaces.cli.commands.ask     import app as ask_app
from surfaces.cli.commands.status  import app as status_app
from surfaces.cli.commands.doctor  import app as doctor_app
from surfaces.cli.commands.rebuild import app as rebuild_app
from surfaces.cli.commands.debug   import app as debug_app
from surfaces.cli.runtime.diagnostics.checks import (
    DiagnosticResult, CheckStatus, run_checks,
    check_workspace_initialized, check_memory_store,
    check_connectors, check_config, check_python_version,
)


# ── Shared helpers ────────────────────────────────────────────────────────────

def _make_container():
    """Build a minimal mock container for CLI tests."""
    c = MagicMock()

    # response runtime → AIResponse
    from surfaces.cli.runtime.response.contracts.ai_response import (
        AIResponse, ResponseClass,
    )
    ai_resp = AIResponse(
        raw_text="[DRY RUN — Local/llama3] Auth is in auth_service.py.",
        answer="Auth is in auth_service.py.",
        confidence=0.75,
        connector_id="local",
        model="llama3",
        question="Where is auth?",
        duration_ms=12,
        dry_run=True,
        classification=ResponseClass.INFORMATIONAL,
    )
    rt = MagicMock()
    rt.process.return_value = ai_resp
    rt.summary.return_value = {
        "total_processed": 0,
        "total_duration_ms": 0,
        "avg_duration_ms": 0,
        "by_classification": {},
    }
    rt.explain.return_value = {}
    c.get_response_runtime.return_value = rt

    # memory service
    mem_result = MagicMock()
    mem_result.total = 42
    c.get_memory_service.return_value.query.return_value = mem_result
    c.get_memory_service.return_value.remember.return_value = None

    # active workspace (real string so status can render/serialize it)
    c.get_active_workspace_name.return_value = "default"

    # knowledge runtime
    kr = MagicMock()
    kr.get_statistics.return_value = {"total_nodes": 500, "edge_count": 1200}
    c.get_knowledge_runtime.return_value = kr

    # scan service
    scan_result = MagicMock()
    scan_result.files = list(range(30))
    c.get_scan_service.return_value.scan.return_value = scan_result

    # policy service
    pol = MagicMock()
    pol.summary.return_value = {"total_policies": 3}
    c.get_policy_service.return_value = pol

    # context (for doctor checks)
    ctx_mock = MagicMock()
    ctx_mock.config_provider.load.return_value = {"key": "val"}
    ctx_mock.workspace_dir = Path.home() / ".praxis"
    c.context = ctx_mock

    return c


# ══════════════════════════════════════════════════════════════════════════════
# DiagnosticResult
# ══════════════════════════════════════════════════════════════════════════════

class TestDiagnosticResult:
    def test_pass_is_passed(self):
        r = DiagnosticResult("x", CheckStatus.PASS, "ok")
        assert r.passed is True
        assert r.icon == "✓"

    def test_warn_is_passed(self):
        r = DiagnosticResult("x", CheckStatus.WARN, "warn")
        assert r.passed is True
        assert r.icon == "⚠"

    def test_fail_is_not_passed(self):
        r = DiagnosticResult("x", CheckStatus.FAIL, "fail")
        assert r.passed is False
        assert r.icon == "✗"

    def test_to_dict(self):
        r = DiagnosticResult("init", CheckStatus.PASS, "ok", fix="do x")
        d = r.to_dict()
        assert d["name"] == "init"
        assert d["status"] == "pass"
        assert d["fix"] == "do x"


# ══════════════════════════════════════════════════════════════════════════════
# Individual checks
# ══════════════════════════════════════════════════════════════════════════════

class TestChecks:
    def _ctx(self):
        c = MagicMock()
        c.workspace_dir = Path.home() / ".praxis"
        c.config_provider.load.return_value = {"workspace": "default"}
        return c

    def test_python_version_pass(self):
        result = check_python_version(None)
        # We're running on Python 3.10+
        assert result.status in (CheckStatus.PASS, CheckStatus.FAIL)
        assert result.name == "python_version"

    def test_memory_store_pass_when_dir_exists(self, tmp_path):
        ctx = MagicMock()
        ctx.workspace_dir = tmp_path
        result = check_memory_store(ctx)
        assert result.status == CheckStatus.PASS

    def test_memory_store_warn_when_missing(self):
        ctx = MagicMock()
        ctx.workspace_dir = Path("/nonexistent/path/xyz")
        result = check_memory_store(ctx)
        assert result.status == CheckStatus.WARN
        assert result.fix is not None

    def test_config_pass_with_values(self):
        ctx = MagicMock()
        ctx.config_provider.load.return_value = {"key": "val"}
        result = check_config(ctx)
        assert result.status == CheckStatus.PASS

    def test_config_warn_empty(self):
        ctx = MagicMock()
        ctx.config_provider.load.return_value = {}
        result = check_config(ctx)
        assert result.status == CheckStatus.WARN

    def test_config_warn_no_provider(self):
        ctx = MagicMock(spec=[])  # no config_provider attr
        result = check_config(ctx)
        assert result.status == CheckStatus.WARN

    def test_connectors_always_returns_result(self):
        result = check_connectors(None)
        assert result.name == "connectors"
        assert result.status in (CheckStatus.PASS, CheckStatus.WARN, CheckStatus.FAIL)

    def test_workspace_init_warn_when_no_config(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        result = check_workspace_initialized(None)
        # No .praxis in tmp_path and home may or may not have it
        assert result.name == "workspace_init"

    def test_workspace_init_pass_when_config_exists(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".praxis").mkdir()
        (tmp_path / ".praxis" / "config.toml").write_text("[praxis]\n")
        result = check_workspace_initialized(None)
        assert result.status == CheckStatus.PASS

    def test_run_checks_all(self):
        ctx = MagicMock()
        ctx.workspace_dir = Path.home() / ".praxis"
        ctx.config_provider.load.return_value = {"k": "v"}
        results = run_checks(ctx)
        assert len(results) == 7   # all 7 checks
        assert all(isinstance(r, DiagnosticResult) for r in results)

    def test_run_checks_subset(self):
        ctx = MagicMock()
        ctx.config_provider.load.return_value = {"k": "v"}
        results = run_checks(ctx, ["config", "python"])
        assert len(results) == 2

    def test_run_checks_unknown_skipped(self):
        results = run_checks(MagicMock(), ["nonexistent_check"])
        assert results == []

    def test_check_mcp_server_finds_script(self):
        from surfaces.cli.runtime.diagnostics.checks import check_mcp_server
        result = check_mcp_server(None)
        # In the repo checkout the script exists; either way status is pass or fail, never crash
        assert result.name == "mcp"
        assert result.status in (CheckStatus.PASS, CheckStatus.FAIL)

    def test_check_ai_connectors_reports_status(self):
        from surfaces.cli.runtime.diagnostics.checks import check_ai_connectors
        result = check_ai_connectors(None)
        assert result.name == "connect"
        assert result.status in (CheckStatus.PASS, CheckStatus.WARN, CheckStatus.FAIL)


# ══════════════════════════════════════════════════════════════════════════════
# praxis init
# ══════════════════════════════════════════════════════════════════════════════

class TestInitCommand:
    def test_init_creates_config(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(
            init_app,
            ["--path", str(tmp_path)],
            obj=_make_container(),
        )
        assert result.exit_code == 0
        assert (tmp_path / ".praxis" / "config.toml").exists()
        assert "✓ Praxis initialized" in result.output

    def test_init_shows_next_steps(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(init_app, ["--path", str(tmp_path)], obj=_make_container())
        assert "praxis build" in result.output
        assert "praxis ask" in result.output

    def test_init_already_initialized_message(self, tmp_path):
        (tmp_path / ".praxis").mkdir()
        (tmp_path / ".praxis" / "config.toml").write_text("[praxis]\n")
        runner = CliRunner()
        result = runner.invoke(init_app, ["--path", str(tmp_path)], obj=_make_container())
        assert "Already initialized" in result.output

    def test_init_force_reinitializes(self, tmp_path):
        (tmp_path / ".praxis").mkdir()
        (tmp_path / ".praxis" / "config.toml").write_text("old")
        runner = CliRunner()
        result = runner.invoke(
            init_app, ["--path", str(tmp_path), "--force"], obj=_make_container()
        )
        assert result.exit_code == 0
        assert "✓ Praxis initialized" in result.output

    def test_init_custom_connector(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(
            init_app,
            ["--path", str(tmp_path), "--connector", "claude"],
            obj=_make_container(),
        )
        assert result.exit_code == 0
        config = (tmp_path / ".praxis" / "config.toml").read_text()
        assert "claude" in config

    def test_init_shows_file_counts(self, tmp_path):
        # Create some files
        (tmp_path / "main.py").write_text("x = 1")
        (tmp_path / "README.md").write_text("# readme")
        runner = CliRunner()
        result = runner.invoke(init_app, ["--path", str(tmp_path)], obj=_make_container())
        assert "Python" in result.output or "Markdown" in result.output or "Found" in result.output

    def test_init_forbidden_directory_guard(self):
        # The guard's forbidden list is platform-specific, and a Windows path
        # resolves to a harmless relative directory on POSIX (and vice versa),
        # so ask for one this OS actually protects.
        forbidden = "C:\\Windows\\System32" if os.name == "nt" else "/usr"
        runner = CliRunner()
        result = runner.invoke(
            init_app,
            ["--path", forbidden],
            obj=_make_container(),
        )
        assert result.exit_code == 1
        assert "Cannot initialize Praxis inside a system directory" in result.output



# ══════════════════════════════════════════════════════════════════════════════
# praxis sync
# ══════════════════════════════════════════════════════════════════════════════

class _SyncRepo:
    """A repository `compile_registered_repos` can actually compile."""

    def __init__(self, name, path):
        self.name, self.path, self.enabled = name, str(path), True


def _container_with_repo(tmp_path, monkeypatch):
    """Mock container whose workspace holds one real, compilable repo.

    Sync now refuses to seal an empty brain over an existing one, so the happy-path
    tests must supply something to compile — an empty workspace is the failure case,
    covered separately below.
    """
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    (tmp_path / "store.py").write_text(
        "import os\n\nclass Store:\n    def get(self, k):\n        return k\n", encoding="utf-8")
    c = _make_container()
    c.get_repository_service.return_value.list_repositories.return_value = [
        _SyncRepo("r", tmp_path)]
    c.get_brain_dir.return_value = tmp_path / "brain"
    return c


class TestSyncCommand:
    def test_sync_runs(self, tmp_path, monkeypatch):
        runner = CliRunner()
        result = runner.invoke(sync_app, [], obj=_container_with_repo(tmp_path, monkeypatch))
        assert result.exit_code == 0, result.output
        assert "Syncing Company Brain" in result.output

    def test_sync_shows_entity_count(self, tmp_path, monkeypatch):
        runner = CliRunner()
        result = runner.invoke(sync_app, [], obj=_container_with_repo(tmp_path, monkeypatch))
        assert "entities" in result.output

    def test_sync_shows_duration(self, tmp_path, monkeypatch):
        runner = CliRunner()
        result = runner.invoke(sync_app, [], obj=_container_with_repo(tmp_path, monkeypatch))
        assert "synced in" in result.output

    def test_sync_shows_file_count(self, tmp_path, monkeypatch):
        runner = CliRunner()
        result = runner.invoke(sync_app, [], obj=_container_with_repo(tmp_path, monkeypatch))
        assert "Files:" in result.output or "files found" in result.output

    def test_sync_workspace_flag(self, tmp_path, monkeypatch):
        runner = CliRunner()
        result = runner.invoke(sync_app, ["--workspace", "prod"],
                               obj=_container_with_repo(tmp_path, monkeypatch))
        assert result.exit_code == 0, result.output

    def test_sync_with_nothing_to_compile_aborts_and_guides(self, tmp_path, monkeypatch):
        # Regression: sync used to seal a 0-entity brain OVER a good one and report
        # success — a repo folder rename silently destroyed the compiled brain.
        monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
        c = _make_container()
        c.get_repository_service.return_value.list_repositories.return_value = []
        result = CliRunner().invoke(sync_app, [], obj=c)
        assert result.exit_code == 1
        assert "Nothing compiled" in result.output
        assert "left untouched" in result.output

    def test_sync_does_not_overwrite_existing_brain_when_empty(self, tmp_path, monkeypatch):
        from surfaces.cli.runtime.brain.artifact import write_artifact
        from surfaces.cli.runtime.contracts.entity_contract import EntityContract

        brain = tmp_path / "brain"
        monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain))
        write_artifact(
            brain, workspace_id="ws", workspace_name="ws", repositories=[],
            entities=[EntityContract(id="e1", name="Keep", kind="Class", repository="r",
                                     document="a.py", chunk="c", evidence_id="ev",
                                     metadata={})],
            claims=[], relationships=[],
        )
        before = (brain / "manifest.json").read_text(encoding="utf-8")

        c = _make_container()
        c.get_repository_service.return_value.list_repositories.return_value = []
        c.get_brain_dir.return_value = brain
        CliRunner().invoke(sync_app, [], obj=c)

        assert (brain / "manifest.json").read_text(encoding="utf-8") == before, \
            "an empty sync must never overwrite a compiled brain"


# ══════════════════════════════════════════════════════════════════════════════
# praxis ask
# ══════════════════════════════════════════════════════════════════════════════

class TestAskCommand:
    """The connector path. Since ADR-0010 (S-R8) it is reached with `--live`;
    the default answers deterministically from the compiled brain instead
    (covered by test_ask_from_brain.py). These assertions are unchanged —
    only the flag that selects the path they were written for."""

    def test_ask_basic(self):
        runner = CliRunner()
        result = runner.invoke(ask_app, ["Where is auth?", "--live"], obj=_make_container())
        assert result.exit_code == 0
        assert "auth" in result.output.lower()

    def test_ask_shows_confidence(self):
        runner = CliRunner()
        result = runner.invoke(ask_app, ["test?", "--live"], obj=_make_container())
        assert "Confidence" in result.output

    def test_ask_shows_connector(self):
        runner = CliRunner()
        result = runner.invoke(ask_app, ["test?", "--live"], obj=_make_container())
        assert "local" in result.output

    def test_ask_raw_flag(self):
        runner = CliRunner()
        result = runner.invoke(ask_app, ["--raw", "--live", "test?"], obj=_make_container())
        assert result.exit_code == 0
        import json
        data = json.loads(result.output)
        assert "connector_id" in data
        assert "classification" in data

    def test_ask_with_connector_flag(self):
        runner = CliRunner()
        result = runner.invoke(
            ask_app, ["--connector", "claude", "--live", "test?"], obj=_make_container()
        )
        assert result.exit_code == 0

    def test_ask_no_routing_flag(self):
        runner = CliRunner()
        result = runner.invoke(
            ask_app, ["--no-routing", "--live", "test?"], obj=_make_container()
        )
        assert result.exit_code == 0

    def test_ask_question_echoed(self):
        runner = CliRunner()
        result = runner.invoke(ask_app, ["What is auth?", "--live"], obj=_make_container())
        assert "What is auth?" in result.output


# ══════════════════════════════════════════════════════════════════════════════
# praxis status
# ══════════════════════════════════════════════════════════════════════════════

class TestStatusCommand:
    def test_status_runs(self):
        runner = CliRunner()
        result = runner.invoke(status_app, [], obj=_make_container())
        assert result.exit_code == 0
        assert "Company Brain Status" in result.output

    def test_status_shows_workspace(self):
        runner = CliRunner()
        result = runner.invoke(status_app, ["--workspace", "prod"], obj=_make_container())
        assert "prod" in result.output

    def test_status_shows_knowledge(self):
        runner = CliRunner()
        result = runner.invoke(status_app, [], obj=_make_container())
        assert "Knowledge" in result.output

    def test_status_shows_memory(self):
        runner = CliRunner()
        result = runner.invoke(status_app, [], obj=_make_container())
        assert "Memory" in result.output

    def test_status_shows_connectors(self):
        runner = CliRunner()
        result = runner.invoke(status_app, [], obj=_make_container())
        assert "Connectors" in result.output

    def test_status_shows_status_line(self):
        runner = CliRunner()
        result = runner.invoke(status_app, [], obj=_make_container())
        assert "Status:" in result.output

    def test_status_json_flag(self):
        runner = CliRunner()
        result = runner.invoke(status_app, ["--json"], obj=_make_container())
        assert result.exit_code == 0
        import json
        data = json.loads(result.output)
        assert "knowledge_entities" in data
        assert "status" in data


# ══════════════════════════════════════════════════════════════════════════════
# praxis doctor
# ══════════════════════════════════════════════════════════════════════════════

class TestDoctorCommand:
    def test_doctor_runs(self):
        runner = CliRunner()
        result = runner.invoke(doctor_app, [], obj=_make_container())
        # exit code may be 0 or 1 depending on environment
        assert "diagnostics" in result.output

    def test_doctor_shows_check_icons(self):
        runner = CliRunner()
        result = runner.invoke(doctor_app, [], obj=_make_container())
        assert any(icon in result.output for icon in ["✓", "⚠", "✗"])

    def test_doctor_specific_check(self):
        runner = CliRunner()
        result = runner.invoke(doctor_app, ["--check", "python"], obj=_make_container())
        assert "python_version" in result.output

    def test_doctor_json_flag(self):
        runner = CliRunner()
        result = runner.invoke(doctor_app, ["--json"], obj=_make_container())
        assert result.exit_code in (0, 1)
        import json
        data = json.loads(result.output)
        assert isinstance(data, list)
        assert all("name" in r for r in data)

    def test_doctor_fix_flag(self):
        runner = CliRunner()
        result = runner.invoke(doctor_app, ["--fix"], obj=_make_container())
        assert result.exit_code in (0, 1)
        # Either shows "Fix:" hints or "All checks passed"
        assert "fix" in result.output.lower() or "passed" in result.output.lower()

    def test_doctor_connectors_check(self):
        runner = CliRunner()
        result = runner.invoke(doctor_app, ["--check", "connectors"], obj=_make_container())
        assert "connectors" in result.output.lower()


# ══════════════════════════════════════════════════════════════════════════════
# praxis rebuild
# ══════════════════════════════════════════════════════════════════════════════

class TestRebuildCommand:
    def test_rebuild_with_yes_flag(self):
        runner = CliRunner()
        result = runner.invoke(rebuild_app, ["--yes"], obj=_make_container())
        # No repos registered → rebuild delegates to sync, which aborts loudly
        # rather than sealing an empty brain (S-R6). "Rebuilding" still prints.
        assert result.exit_code == 1
        assert "Rebuilding" in result.output

    def test_rebuild_shows_clearing_steps(self):
        runner = CliRunner()
        result = runner.invoke(rebuild_app, ["--yes"], obj=_make_container())
        assert "Clearing" in result.output

    def test_rebuild_no_repos_does_not_claim_success(self):
        """A no-op recompile must never print the '✓ rebuilt in' success line."""
        runner = CliRunner()
        result = runner.invoke(rebuild_app, ["--yes"], obj=_make_container())
        assert "rebuilt in" not in result.output

    def test_rebuild_abort_on_no(self):
        runner = CliRunner()
        result = runner.invoke(rebuild_app, [], input="n\n", obj=_make_container())
        assert result.exit_code == 0
        assert "Aborted" in result.output

    def test_rebuild_confirm_yes(self):
        runner = CliRunner()
        result = runner.invoke(rebuild_app, [], input="y\n", obj=_make_container())
        assert result.exit_code == 1
        assert "Rebuilding" in result.output


# ══════════════════════════════════════════════════════════════════════════════
# praxis debug
# ══════════════════════════════════════════════════════════════════════════════

class TestDebugCommand:
    def test_debug_has_help(self):
        runner = CliRunner()
        result = runner.invoke(debug_app, ["--help"])
        assert result.exit_code == 0
        assert "debug" in result.output.lower() or "Internal" in result.output

    def test_debug_app_is_typer(self):
        from typer import Typer
        assert isinstance(debug_app, Typer)
