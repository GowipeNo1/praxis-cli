"""Integration tests — ConnectorService, ConnectorRuntime, and CLI commands."""
import json
import pytest
from unittest.mock import MagicMock
from typer.testing import CliRunner

from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
from surfaces.cli.runtime.connector.contracts.connector_result import ConnectorResult
from surfaces.cli.runtime.connector.connector_registry import build_default_registry
from surfaces.cli.runtime.connector.runtime import ConnectorRuntime
from surfaces.cli.runtime.services.connector_service import ConnectorService
from surfaces.cli.commands.connectors import app as connectors_app


def _make_context_runtime():
    from surfaces.cli.runtime.context.contracts.context_package import ContextPackage
    from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
    from surfaces.cli.runtime.context.contracts.context_metadata import ContextMetadata
    mock_rt = MagicMock()
    q = ContextQuery(question="test?", workspace="ws1")
    meta = ContextMetadata(build_duration_ms=3, sources_consulted=["memory"])
    pkg = ContextPackage(query=q, workspace="ws1", timestamp="2025-01-01T00:00:00+00:00", metadata=meta)
    mock_rt.build.return_value = pkg
    return mock_rt


def _make_service(memory_svc=None):
    return ConnectorService(
        context_runtime=_make_context_runtime(),
        memory_service=memory_svc,
    )


def _make_runtime(memory_svc=None):
    return ConnectorRuntime(_make_service(memory_svc))


def _make_ctx(memory_svc=None):
    rt = _make_runtime(memory_svc)
    mock_container = MagicMock()
    mock_container.get_connector_runtime.return_value = rt
    return mock_container


# ── ConnectorService ──────────────────────────────────────────────────────────
class TestConnectorService:
    def test_query_local_dry_run(self):
        svc = _make_service()
        req = ConnectorRequest(question="What is auth?", connector_id="local")
        result = svc.query(req)
        assert isinstance(result, ConnectorResult)
        assert result.connector_id == "local"
        assert "DRY RUN" in result.answer

    def test_query_claude_dry_run(self):
        svc = _make_service()
        req = ConnectorRequest(question="test?", connector_id="claude")
        result = svc.query(req)
        assert result.connector_id == "claude"

    def test_query_openai_dry_run(self):
        svc = _make_service()
        req = ConnectorRequest(question="test?", connector_id="openai")
        result = svc.query(req)
        assert result.connector_id == "openai"

    def test_query_gemini_dry_run(self):
        svc = _make_service()
        req = ConnectorRequest(question="test?", connector_id="gemini")
        result = svc.query(req)
        assert result.connector_id == "gemini"

    def test_query_mcp(self):
        svc = _make_service()
        req = ConnectorRequest(question="test?", connector_id="mcp")
        result = svc.query(req)
        data = json.loads(result.answer)
        assert data["protocol"] == "mcp"

    def test_unknown_connector_raises(self):
        from surfaces.cli.core.errors import ConnectorError
        svc = _make_service()
        req = ConnectorRequest(question="test?", connector_id="nonexistent")
        with pytest.raises(ConnectorError):
            svc.query(req)

    def test_summary_increments(self):
        svc = _make_service()
        req = ConnectorRequest(question="q?", connector_id="local")
        svc.query(req)
        svc.query(req)
        stats = svc.summary()
        assert stats["total_queries"] == 2
        assert stats["per_connector"]["local"] == 2

    def test_summary_structure(self):
        svc = _make_service()
        stats = svc.summary()
        assert "total_queries" in stats
        assert "avg_duration_ms" in stats
        assert "registered_connectors" in stats

    def test_list_connectors(self):
        svc = _make_service()
        ids = svc.list_connectors()
        assert "local" in ids
        assert "claude" in ids

    def test_memory_recording(self, tmp_path):
        from surfaces.cli.runtime.services.memory_service import MemoryService
        from surfaces.cli.runtime.memory.contracts.memory_query import MemoryQuery
        mem_svc = MemoryService(tmp_path, "ws1")
        svc = _make_service(memory_svc=mem_svc)
        req = ConnectorRequest(question="auth?", connector_id="local")
        svc.query(req)
        result = mem_svc.query(MemoryQuery(source="connector"))
        assert result.total == 1
        assert result.records[0].memory_type == "EXECUTION"


# ── ConnectorRuntime ──────────────────────────────────────────────────────────
class TestConnectorRuntime:
    def test_query_returns_result(self):
        rt = _make_runtime()
        req = ConnectorRequest(question="test?", connector_id="local")
        result = rt.query(req)
        assert isinstance(result, ConnectorResult)

    def test_explain_empty_before_query(self):
        rt = _make_runtime()
        assert rt.explain() == {}

    def test_explain_after_query(self):
        rt = _make_runtime()
        req = ConnectorRequest(question="test?", connector_id="local")
        rt.query(req)
        detail = rt.explain()
        assert "connector_id" in detail
        assert detail["connector_id"] == "local"

    def test_list_connectors(self):
        rt = _make_runtime()
        ids = rt.list_connectors()
        assert "local" in ids

    def test_summary_structure(self):
        rt = _make_runtime()
        stats = rt.summary()
        assert "total_queries" in stats


# ── CLI ───────────────────────────────────────────────────────────────────────
class TestConnectorCLI:
    def test_list_command(self):
        runner = CliRunner()
        result = runner.invoke(connectors_app, ["list"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "local" in result.output

    def test_query_command_local(self):
        runner = CliRunner()
        result = runner.invoke(
            connectors_app,
            ["query", "Where is auth?", "--connector", "local"],
            obj=_make_ctx(),
        )
        assert result.exit_code == 0
        assert "local" in result.output
        assert "DRY RUN" in result.output

    def test_query_command_claude(self):
        runner = CliRunner()
        result = runner.invoke(
            connectors_app,
            ["query", "test?", "--connector", "claude"],
            obj=_make_ctx(),
        )
        assert result.exit_code == 0
        assert "claude" in result.output

    def test_summary_no_queries(self):
        runner = CliRunner()
        result = runner.invoke(connectors_app, ["summary"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "Total queries" in result.output

    def test_explain_no_query(self):
        runner = CliRunner()
        result = runner.invoke(connectors_app, ["explain"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "No connector query" in result.output

    def test_explain_after_query(self):
        runner = CliRunner()
        ctx = _make_ctx()
        req = ConnectorRequest(question="test?", connector_id="local")
        ctx.get_connector_runtime().query(req)
        result = runner.invoke(connectors_app, ["explain"], obj=ctx)
        assert result.exit_code == 0
        assert "connector_id" in result.output

    def test_summary_after_query(self):
        runner = CliRunner()
        ctx = _make_ctx()
        req = ConnectorRequest(question="test?", connector_id="local")
        ctx.get_connector_runtime().query(req)
        result = runner.invoke(connectors_app, ["summary"], obj=ctx)
        assert result.exit_code == 0
        assert "local" in result.output
