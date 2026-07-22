"""Integration tests — ResponseService, ResponseRuntime, and CLI commands."""
import pytest
from unittest.mock import MagicMock
from typer.testing import CliRunner

from surfaces.cli.runtime.response.contracts.ai_response import AIResponse, ResponseClass
from surfaces.cli.runtime.response.contracts.response_query import ResponseQuery
from surfaces.cli.runtime.response.runtime import ResponseRuntime
from surfaces.cli.runtime.services.response_service import ResponseService
from surfaces.cli.commands.response import app as response_app


def _make_connector_result(answer="[DRY RUN — Local/llama3] stub."):
    from surfaces.cli.runtime.connector.contracts.connector_result import ConnectorResult
    return ConnectorResult(
        answer=answer,
        connector_id="local",
        model="llama3",
        question="What is auth?",
        duration_ms=5,
        prompt_used="prompt...",
        dry_run=True,
        metadata={"formatter": "local"},
        context_summary={"sources_consulted": ["memory"]},
    )


def _make_connector_runtime(answer="[DRY RUN — Local/llama3] stub."):
    mock_rt = MagicMock()
    mock_rt.query.return_value = _make_connector_result(answer)
    return mock_rt


def _make_service(answer="[DRY RUN — Local/llama3] stub.", memory_svc=None):
    return ResponseService(
        connector_runtime=_make_connector_runtime(answer),
        memory_service=memory_svc,
    )


def _make_runtime(answer="[DRY RUN — Local/llama3] stub.", memory_svc=None):
    return ResponseRuntime(_make_service(answer, memory_svc))


def _make_ctx(answer="[DRY RUN — Local/llama3] stub."):
    rt = _make_runtime(answer)
    mock_container = MagicMock()
    mock_container.get_response_runtime.return_value = rt
    return mock_container


# ── ResponseService ───────────────────────────────────────────────────────────
class TestResponseService:
    def test_returns_ai_response(self):
        svc = _make_service()
        result = svc.process(ResponseQuery(question="test?"))
        assert isinstance(result, AIResponse)

    def test_classification_informational(self):
        svc = _make_service()
        result = svc.process(ResponseQuery(question="test?"))
        assert result.classification in (
            ResponseClass.INFORMATIONAL, ResponseClass.AMBIGUOUS
        )

    def test_dry_run_flag_preserved(self):
        svc = _make_service()
        result = svc.process(ResponseQuery(question="test?", dry_run=True))
        assert result.dry_run is True

    def test_connector_id_preserved(self):
        svc = _make_service()
        result = svc.process(ResponseQuery(question="test?", connector_id="local"))
        assert result.connector_id == "local"

    def test_actionable_response(self):
        svc = _make_service(answer="Please save this decision about JWT tokens.")
        # Use threshold=0.0 so any valid response with actions becomes ACTIONABLE
        result = svc.process(ResponseQuery(question="test?", confidence_threshold=0.0))
        assert result.classification == ResponseClass.ACTIONABLE
        assert any(a.action_type == "remember" for a in result.actions)


    def test_policy_violation_response(self):
        svc = _make_service(answer="This violates a policy in the codebase.")
        result = svc.process(ResponseQuery(question="test?"))
        assert any(a.action_type == "evaluate_policy" for a in result.actions)

    def test_routing_disabled(self):
        svc = _make_service(answer="Save this decision.")
        result = svc.process(ResponseQuery(question="test?", enable_routing=False))
        assert result.routed_to == []

    def test_routing_enabled_with_actions(self):
        svc = _make_service(answer="Save this decision for later.")
        result = svc.process(ResponseQuery(question="test?", enable_routing=True))
        # Router runs but memory_svc is None so routed_to may contain action types
        assert isinstance(result.routed_to, list)

    def test_error_response_on_refusal(self):
        svc = _make_service(answer="I'm unable to help with that.")
        result = svc.process(ResponseQuery(question="test?"))
        assert result.classification == ResponseClass.ERROR

    def test_summary_increments(self):
        svc = _make_service()
        svc.process(ResponseQuery(question="q1?"))
        svc.process(ResponseQuery(question="q2?"))
        stats = svc.summary()
        assert stats["total_processed"] == 2

    def test_summary_by_classification(self):
        svc = _make_service()
        svc.process(ResponseQuery(question="q?"))
        stats = svc.summary()
        assert sum(stats["by_classification"].values()) >= 1

    def test_memory_recording(self, tmp_path):
        from surfaces.cli.runtime.services.memory_service import MemoryService
        from surfaces.cli.runtime.memory.contracts.memory_query import MemoryQuery
        mem_svc = MemoryService(tmp_path, "ws1")
        svc = _make_service(memory_svc=mem_svc)
        svc.process(ResponseQuery(question="auth?"))
        records = mem_svc.query(MemoryQuery(source="response"))
        assert records.total == 1
        assert records.records[0].memory_type == "EXECUTION"

    def test_structured_data_extraction(self):
        svc = _make_service(answer="Status: active\nOwner: engineering")
        result = svc.process(ResponseQuery(question="test?"))
        assert result.structured_data.get("status") == "active"

    def test_answer_cleaned(self):
        svc = _make_service(answer="[DRY RUN — Local/llama3] Actual answer here.")
        result = svc.process(ResponseQuery(question="test?"))
        assert not result.answer.startswith("[DRY RUN")

    def test_metadata_contains_valid(self):
        svc = _make_service()
        result = svc.process(ResponseQuery(question="test?"))
        assert "valid" in result.metadata


# ── ResponseRuntime ───────────────────────────────────────────────────────────
class TestResponseRuntime:
    def test_process_returns_ai_response(self):
        rt = _make_runtime()
        result = rt.process(ResponseQuery(question="test?"))
        assert isinstance(result, AIResponse)

    def test_explain_empty_before_process(self):
        rt = _make_runtime()
        assert rt.explain() == {}

    def test_explain_after_process(self):
        rt = _make_runtime()
        rt.process(ResponseQuery(question="test?"))
        detail = rt.explain()
        assert "connector_id" in detail
        assert "classification" in detail

    def test_summary_structure(self):
        rt = _make_runtime()
        stats = rt.summary()
        assert "total_processed" in stats
        assert "by_classification" in stats


# ── CLI ───────────────────────────────────────────────────────────────────────
class TestResponseCLI:
    def test_ask_command(self):
        runner = CliRunner()
        result = runner.invoke(
            response_app,
            ["ask", "Where is auth?"],
            obj=_make_ctx(),
        )
        assert result.exit_code == 0
        assert "Classification" in result.output
        assert "Confidence" in result.output

    def test_ask_command_answer_shown(self):
        runner = CliRunner()
        result = runner.invoke(
            response_app,
            ["ask", "test?", "--connector", "local"],
            obj=_make_ctx(),
        )
        assert result.exit_code == 0
        assert "Answer:" in result.output

    def test_summary_no_responses(self):
        runner = CliRunner()
        result = runner.invoke(response_app, ["summary"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "Total processed" in result.output

    def test_explain_no_response(self):
        runner = CliRunner()
        result = runner.invoke(response_app, ["explain"], obj=_make_ctx())
        assert result.exit_code == 0
        assert "No response has been processed" in result.output

    def test_explain_after_ask(self):
        runner = CliRunner()
        ctx = _make_ctx()
        ctx.get_response_runtime().process(ResponseQuery(question="test?"))
        result = runner.invoke(response_app, ["explain"], obj=ctx)
        assert result.exit_code == 0
        assert "connector_id" in result.output

    def test_summary_after_ask(self):
        runner = CliRunner()
        ctx = _make_ctx()
        ctx.get_response_runtime().process(ResponseQuery(question="test?"))
        result = runner.invoke(response_app, ["summary"], obj=ctx)
        assert result.exit_code == 0
        assert "Total processed" in result.output

    def test_ask_with_no_routing(self):
        runner = CliRunner()
        result = runner.invoke(
            response_app,
            ["ask", "Save this.", "--no-routing"],
            obj=_make_ctx("Save this decision now."),
        )
        assert result.exit_code == 0
