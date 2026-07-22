"""Integration tests — ContextService and CLI commands."""
import pytest
from pathlib import Path
from unittest.mock import MagicMock
from typer.testing import CliRunner

from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
from surfaces.cli.runtime.context.contracts.context_package import ContextPackage
from surfaces.cli.runtime.context.runtime import ContextRuntime
from surfaces.cli.runtime.services.context_service import ContextService
from surfaces.cli.commands.context import app as context_app


# ── helpers ──────────────────────────────────────────────────────────────────
def _make_service(memory_svc=None):
    """Create a ContextService with all runtimes set to None (unit isolation)."""
    return ContextService(
        knowledge_runtime=None,
        memory_runtime=None,
        policy_runtime=None,
        workflow_service=None,
        event_store=None,
        workspace="ws1",
        memory_service=memory_svc,
    )


def _make_runtime(memory_svc=None):
    return ContextRuntime(_make_service(memory_svc))


def _make_ctx(memory_svc=None):
    runtime = _make_runtime(memory_svc)
    mock_container = MagicMock()
    mock_container.get_context_runtime.return_value = runtime
    return mock_container


# ── ContextService ────────────────────────────────────────────────────────────
class TestContextService:
    def test_build_returns_package(self):
        svc = _make_service()
        q = ContextQuery(question="What is auth?")
        pkg = svc.build(q)
        assert isinstance(pkg, ContextPackage)
        assert pkg.query.question == "What is auth?"

    def test_build_increments_stats(self):
        svc = _make_service()
        q = ContextQuery(question="test")
        svc.build(q)
        svc.build(q)
        stats = svc.summary()
        assert stats["total_builds"] == 2

    def test_summary_structure(self):
        svc = _make_service()
        stats = svc.summary()
        assert "total_builds" in stats
        assert "total_duration_ms" in stats
        assert "avg_duration_ms" in stats
        assert stats["workspace"] == "ws1"

    def test_render_text_basic(self):
        svc = _make_service()
        q = ContextQuery(question="auth question?")
        pkg = svc.build(q)
        text = svc.render_text(pkg)
        assert "auth question?" in text

    def test_render_text_with_memory(self):
        svc = _make_service()
        q = ContextQuery(question="q?")
        pkg = svc.build(q)
        pkg.memory = [{"memory_type": "VIOLATION", "source": "policy", "timestamp": "2025-01-01T00:00:00+00:00"}]
        text = svc.render_text(pkg)
        assert "VIOLATION" in text

    def test_render_text_with_policies(self):
        svc = _make_service()
        q = ContextQuery(question="q?")
        pkg = svc.build(q)
        pkg.policies = [{"policy_id": "P001", "passed": False, "violations": 3}]
        text = svc.render_text(pkg)
        assert "P001" in text
        assert "FAIL" in text

    def test_render_text_with_events(self):
        svc = _make_service()
        q = ContextQuery(question="q?")
        pkg = svc.build(q)
        pkg.events = [{"type": "FileCreated", "source": "fs", "timestamp": "2025-01-01T00:00:00"}]
        text = svc.render_text(pkg)
        assert "FileCreated" in text

    def test_render_text_with_workflows(self):
        svc = _make_service()
        q = ContextQuery(question="q?")
        pkg = svc.build(q)
        pkg.workflows = [{"id": "wf1", "tasks": 3}]
        text = svc.render_text(pkg)
        assert "wf1" in text

    def test_build_records_to_memory(self, tmp_path):
        from surfaces.cli.runtime.services.memory_service import MemoryService
        from surfaces.cli.runtime.memory.contracts.memory_query import MemoryQuery
        mem_svc = MemoryService(tmp_path, "ws1")
        svc = _make_service(memory_svc=mem_svc)
        q = ContextQuery(question="auth?")
        svc.build(q)
        result = mem_svc.query(MemoryQuery(source="context"))
        assert result.total == 1
        assert result.records[0].memory_type == "EXECUTION"


    def test_avg_duration_zero_builds(self):
        svc = _make_service()
        stats = svc.summary()
        assert stats["avg_duration_ms"] == 0


# ── ContextRuntime ────────────────────────────────────────────────────────────
class TestContextRuntime:
    def test_build_returns_package(self):
        rt = _make_runtime()
        pkg = rt.build("Where is auth?")
        assert isinstance(pkg, ContextPackage)

    def test_render_returns_string(self):
        rt = _make_runtime()
        pkg = rt.build("test?")
        text = rt.render(pkg)
        assert isinstance(text, str)
        assert "test?" in text

    def test_summary_structure(self):
        rt = _make_runtime()
        stats = rt.summary()
        assert "total_builds" in stats

    def test_explain_empty_before_build(self):
        rt = _make_runtime()
        assert rt.explain() == {}

    def test_explain_after_build(self):
        rt = _make_runtime()
        rt.build("What is auth?")
        detail = rt.explain()
        assert "build_duration_ms" in detail
        assert "sources_consulted" in detail

    def test_kwargs_forwarded_to_query(self):
        rt = _make_runtime()
        pkg = rt.build("test", workspace="my_ws", include_events=True)
        assert pkg.query.workspace == "my_ws"
        assert pkg.query.include_events is True


# ── CLI ───────────────────────────────────────────────────────────────────────
class TestContextCLI:
    def test_build_command(self):
        runner = CliRunner()
        result = runner.invoke(context_app, ["build", "Where is auth?"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "Where is auth?" in result.output

    def test_render_command(self):
        runner = CliRunner()
        result = runner.invoke(context_app, ["render", "auth?"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "auth?" in result.output

    def test_summary_no_builds(self):
        runner = CliRunner()
        result = runner.invoke(context_app, ["summary"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "Total builds" in result.output

    def test_explain_no_build(self):
        runner = CliRunner()
        result = runner.invoke(context_app, ["explain"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "No context build" in result.output

    def test_explain_after_build(self):
        runner = CliRunner()
        ctx = _make_ctx()
        ctx.get_context_runtime().build("test?")
        result = runner.invoke(context_app, ["explain"], obj=ctx)
        assert result.exit_code == 0
        assert "build_duration_ms" in result.output

    def test_build_with_flags(self):
        runner = CliRunner()
        result = runner.invoke(
            context_app,
            ["build", "test?", "--no-memory", "--workspace", "ws1"],
            obj=_make_ctx(),
        )
        assert result.exit_code == 0
