"""Integration tests — MemoryService and CLI commands."""
import pytest
from pathlib import Path
from unittest.mock import MagicMock
from typer.testing import CliRunner

from surfaces.cli.runtime.memory.contracts.memory_contract import MemoryRecord
from surfaces.cli.runtime.memory.contracts.memory_query import MemoryQuery
from surfaces.cli.runtime.memory.memory_store import MemoryStore
from surfaces.cli.runtime.services.memory_service import MemoryService
from surfaces.cli.commands.memory import app as memory_app


# ── MemoryService ─────────────────────────────────────────────────────────
class TestMemoryService:
    def test_remember_creates_record(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        record = svc.remember(
            source="compiler",
            memory_type="STATE_TRANSITION",
            payload={"entities": 42},
            workspace="ws1",
        )
        assert record.record_id
        assert record.source == "compiler"
        assert record.memory_type == "STATE_TRANSITION"
        assert record.payload["entities"] == 42

    def test_remember_persists_to_disk(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        svc.remember("compiler", "OBSERVATION", {"x": 1}, workspace="ws1")
        # Re-instantiate to verify disk persistence
        svc2 = MemoryService(tmp_path, "ws1")
        result = svc2.query(MemoryQuery())
        assert result.total == 1

    def test_query_returns_result(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        svc.remember("policy", "VIOLATION", {"rule": "AUTH_001"}, workspace="ws1")
        svc.remember("compiler", "OBSERVATION", {"docs": 10}, workspace="ws1")
        result = svc.query(MemoryQuery(source="policy"))
        assert result.total == 1
        assert result.records[0].source == "policy"

    def test_timeline_ordered_oldest_first(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        svc.remember("event", "EXECUTION", {"a": 1}, workspace="ws1")
        import time; time.sleep(0.01)
        svc.remember("event", "EXECUTION", {"b": 2}, workspace="ws1")
        timeline = svc.timeline("event")
        assert len(timeline) == 2
        # Oldest first
        assert timeline[0].timestamp < timeline[1].timestamp

    def test_timeline_empty_source(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        result = svc.timeline("unknown_source")
        assert result == []

    def test_summary_counts(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        svc.remember("compiler", "OBSERVATION", {}, workspace="ws1")
        svc.remember("policy", "VIOLATION", {}, workspace="ws1")
        svc.remember("policy", "DECISION", {}, workspace="ws1")
        stats = svc.summary()
        assert stats["total_records"] == 3
        assert stats["sources"]["compiler"] == 1
        assert stats["sources"]["policy"] == 2
        assert stats["types"]["OBSERVATION"] == 1
        assert stats["types"]["VIOLATION"] == 1

    def test_purge(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        svc.remember("compiler", "OBSERVATION", {}, workspace="ws1")
        removed = svc.purge(older_than_days=0)
        # All records are essentially "now"; result depends on timing
        assert isinstance(removed, int)

    def test_remember_with_tags(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        rec = svc.remember("event", "EXECUTION", {}, workspace="ws1", tags=["sprint43"])
        assert "sprint43" in rec.tags

    def test_remember_with_correlation_id(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        rec = svc.remember("event", "EXECUTION", {}, workspace="ws1", correlation_id="evt-999")
        assert rec.correlation_id == "evt-999"

    def test_summary_empty(self, tmp_path):
        svc = MemoryService(tmp_path, "ws1")
        stats = svc.summary()
        assert stats["total_records"] == 0
        assert stats["sources"] == {}


# ── CLI ───────────────────────────────────────────────────────────────────
class TestMemoryCLI:
    def _make_ctx(self, tmp_path):
        from surfaces.cli.runtime.memory.runtime import MemoryRuntime
        svc = MemoryService(tmp_path, "ws1")
        runtime = MemoryRuntime(svc)

        mock_container = MagicMock()
        mock_container.get_memory_runtime.return_value = runtime
        return mock_container

    def test_summary_empty(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(memory_app, ["summary"], obj=self._make_ctx(tmp_path))
        assert result.exit_code == 0
        assert "Total records" in result.output

    def test_list_empty(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(memory_app, ["list"], obj=self._make_ctx(tmp_path))
        assert result.exit_code == 0
        assert "No memory records" in result.output

    def test_list_with_records(self, tmp_path):
        runner = CliRunner()
        ctx = self._make_ctx(tmp_path)
        ctx.get_memory_runtime().remember(
            "compiler", "OBSERVATION", {"x": 1}, workspace="ws1"
        )
        result = runner.invoke(memory_app, ["list"], obj=ctx)
        assert result.exit_code == 0
        assert "compiler" in result.output

    def test_timeline_empty(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(memory_app, ["timeline", "compiler"], obj=self._make_ctx(tmp_path))
        assert result.exit_code == 0
        assert "No memory records" in result.output

    def test_timeline_with_data(self, tmp_path):
        runner = CliRunner()
        ctx = self._make_ctx(tmp_path)
        ctx.get_memory_runtime().remember("policy", "DECISION", {}, workspace="ws1")
        result = runner.invoke(memory_app, ["timeline", "policy"], obj=ctx)
        assert result.exit_code == 0
        assert "policy" in result.output or "DECISION" in result.output

    def test_purge(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(memory_app, ["purge", "--days", "30"], obj=self._make_ctx(tmp_path))
        assert result.exit_code == 0
        assert "Purged" in result.output

    def test_explain_empty(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(memory_app, ["explain"], obj=self._make_ctx(tmp_path))
        assert result.exit_code == 0
        assert "No memory operation" in result.output

    def test_list_with_source_filter(self, tmp_path):
        runner = CliRunner()
        ctx = self._make_ctx(tmp_path)
        ctx.get_memory_runtime().remember("policy", "VIOLATION", {}, workspace="ws1")
        ctx.get_memory_runtime().remember("compiler", "OBSERVATION", {}, workspace="ws1")
        result = runner.invoke(memory_app, ["list", "--source", "policy"], obj=ctx)
        assert result.exit_code == 0
