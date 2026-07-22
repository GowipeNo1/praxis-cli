"""Unit tests — ConnectorRequest, ConnectorResult, PromptFormatters, BaseConnector, Registry."""
import json
import pytest
from unittest.mock import MagicMock

from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
from surfaces.cli.runtime.connector.contracts.connector_result import ConnectorResult
from surfaces.cli.runtime.connector.formatter import PromptFormatter
from surfaces.cli.runtime.connector.formatters.claude import ClaudeFormatter
from surfaces.cli.runtime.connector.formatters.openai import OpenAIFormatter
from surfaces.cli.runtime.connector.formatters.gemini import GeminiFormatter
from surfaces.cli.runtime.connector.formatters.local import LocalFormatter
from surfaces.cli.runtime.connector.connectors.claude import ClaudeConnector
from surfaces.cli.runtime.connector.connectors.openai import OpenAIConnector
from surfaces.cli.runtime.connector.connectors.gemini import GeminiConnector
from surfaces.cli.runtime.connector.connectors.local import LocalConnector
from surfaces.cli.runtime.connector.connectors.mcp import MCPConnector
from surfaces.cli.runtime.connector.connector_registry import ConnectorRegistry, build_default_registry


def _make_package(question="What is auth?", with_content=False):
    """Build a minimal ContextPackage-like object for formatter tests."""
    from surfaces.cli.runtime.context.contracts.context_package import ContextPackage
    from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
    from surfaces.cli.runtime.context.contracts.context_metadata import ContextMetadata
    q = ContextQuery(question=question, workspace="ws1")
    meta = ContextMetadata(
        build_duration_ms=5,
        sources_consulted=["knowledge", "memory"],
        knowledge_count=1,
        memory_count=1,
    )
    pkg = ContextPackage(query=q, workspace="ws1", timestamp="2025-01-01T00:00:00+00:00", metadata=meta)
    if with_content:
        pkg.knowledge = [{"content": "auth uses JWT tokens", "score": 0.92}]
        pkg.memory = [{"memory_type": "OBSERVATION", "source": "compiler", "timestamp": "2025-01-01T00:00:00+00:00"}]
        pkg.policies = [{"policy_id": "SEC001", "passed": False, "violations": 2}]
        pkg.events = [{"type": "FileCreated", "source": "filesystem", "timestamp": "2025-01-01T00:00:00"}]
    return pkg


# ── ConnectorRequest ──────────────────────────────────────────────────────────
class TestConnectorRequest:
    def test_defaults(self):
        r = ConnectorRequest(question="What is auth?")
        assert r.workspace == "default"
        assert r.connector_id == "local"
        assert r.dry_run is True
        assert r.context_query_kwargs == {}

    def test_custom(self):
        r = ConnectorRequest(
            question="test",
            connector_id="claude",
            dry_run=False,
            workspace="ws1",
        )
        assert r.connector_id == "claude"
        assert r.dry_run is False

    def test_to_dict(self):
        r = ConnectorRequest(question="q?", connector_id="openai")
        d = r.to_dict()
        assert d["question"] == "q?"
        assert d["connector_id"] == "openai"
        assert d["dry_run"] is True


# ── ConnectorResult ───────────────────────────────────────────────────────────
class TestConnectorResult:
    def _make(self):
        return ConnectorResult(
            answer="Here is the answer.",
            connector_id="local",
            model="llama3",
            question="q?",
            duration_ms=42,
            prompt_used="Context: ...",
            dry_run=True,
        )

    def test_construction(self):
        r = self._make()
        assert r.answer == "Here is the answer."
        assert r.duration_ms == 42
        assert r.dry_run is True

    def test_to_dict(self):
        d = self._make().to_dict()
        assert d["connector_id"] == "local"
        assert d["duration_ms"] == 42
        assert "context_summary" in d

    def test_metadata_default(self):
        r = self._make()
        assert r.metadata == {}
        assert r.context_summary == {}


# ── PromptFormatter base ──────────────────────────────────────────────────────
class TestPromptFormatterBase:
    def test_format_raises(self):
        f = PromptFormatter()
        with pytest.raises(NotImplementedError):
            f.format(MagicMock())

    def test_format_system_raises(self):
        f = PromptFormatter()
        with pytest.raises(NotImplementedError):
            f.format_system()

    def test_helper_knowledge_lines(self):
        pkg = _make_package(with_content=True)
        lines = PromptFormatter._knowledge_lines(pkg)
        assert len(lines) == 1
        assert "JWT" in lines[0]
        assert "0.920" in lines[0]

    def test_helper_memory_lines(self):
        pkg = _make_package(with_content=True)
        lines = PromptFormatter._memory_lines(pkg)
        assert len(lines) == 1
        assert "OBSERVATION" in lines[0]

    def test_helper_policy_lines(self):
        pkg = _make_package(with_content=True)
        lines = PromptFormatter._policy_lines(pkg)
        assert "SEC001" in lines[0]
        assert "FAIL" in lines[0]

    def test_helper_event_lines(self):
        pkg = _make_package(with_content=True)
        lines = PromptFormatter._event_lines(pkg)
        assert "FileCreated" in lines[0]

    def test_helper_knowledge_no_score(self):
        pkg = _make_package()
        pkg.knowledge = [{"content": "auth uses tokens"}]
        lines = PromptFormatter._knowledge_lines(pkg)
        assert "auth uses tokens" in lines[0]
        assert "score=" not in lines[0]   # no score suffix when score is absent


    def test_helper_policy_pass(self):
        pkg = _make_package()
        pkg.policies = [{"policy_id": "P1", "passed": True, "violations": 0}]
        lines = PromptFormatter._policy_lines(pkg)
        assert "PASS" in lines[0]


# ── ClaudeFormatter ───────────────────────────────────────────────────────────
class TestClaudeFormatter:
    def test_model_id(self):
        assert ClaudeFormatter.model_id == "claude"

    def test_format_system(self):
        s = ClaudeFormatter().format_system()
        assert len(s) > 10

    def test_format_empty(self):
        pkg = _make_package()
        text = ClaudeFormatter().format(pkg)
        assert "What is auth?" in text
        assert "<question>" in text

    def test_format_with_content(self):
        pkg = _make_package(with_content=True)
        text = ClaudeFormatter().format(pkg)
        assert "<knowledge>" in text
        assert "<memory>" in text
        assert "<policies>" in text
        assert "<events>" in text

    def test_format_includes_meta(self):
        pkg = _make_package(with_content=True)
        text = ClaudeFormatter().format(pkg)
        assert "context_meta" in text


# ── OpenAIFormatter ───────────────────────────────────────────────────────────
class TestOpenAIFormatter:
    def test_model_id(self):
        assert OpenAIFormatter.model_id == "openai"

    def test_format_system(self):
        s = OpenAIFormatter().format_system()
        assert "assistant" in s.lower()

    def test_format_basic(self):
        pkg = _make_package()
        text = OpenAIFormatter().format(pkg)
        assert "**Question:**" in text

    def test_format_with_content(self):
        pkg = _make_package(with_content=True)
        text = OpenAIFormatter().format(pkg)
        assert "### Knowledge" in text
        assert "### Policy State" in text


# ── GeminiFormatter ───────────────────────────────────────────────────────────
class TestGeminiFormatter:
    def test_model_id(self):
        assert GeminiFormatter.model_id == "gemini"

    def test_format_basic(self):
        pkg = _make_package()
        text = GeminiFormatter().format(pkg)
        assert "QUESTION:" in text

    def test_format_with_content(self):
        pkg = _make_package(with_content=True)
        text = GeminiFormatter().format(pkg)
        assert "KNOWLEDGE:" in text
        assert "POLICY STATE:" in text


# ── LocalFormatter ────────────────────────────────────────────────────────────
class TestLocalFormatter:
    def test_model_id(self):
        assert LocalFormatter.model_id == "local"

    def test_format_basic(self):
        pkg = _make_package()
        text = LocalFormatter().format(pkg)
        assert "Question:" in text

    def test_format_with_content(self):
        pkg = _make_package(with_content=True)
        text = LocalFormatter().format(pkg)
        assert "Knowledge:" in text
        assert "Policies:" in text


# ── Connector dry-run ─────────────────────────────────────────────────────────
class TestConnectorDryRun:
    def _make_context_runtime(self):
        mock_rt = MagicMock()
        mock_pkg = _make_package(with_content=True)
        mock_rt.build.return_value = mock_pkg
        return mock_rt

    def _run(self, connector, question="What is auth?"):
        from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
        request = ConnectorRequest(question=question, dry_run=True)
        return connector.query(request, self._make_context_runtime())

    def test_claude_dry_run(self):
        result = self._run(ClaudeConnector())
        assert "DRY RUN" in result.answer
        assert result.connector_id == "claude"
        assert result.dry_run is True

    def test_openai_dry_run(self):
        result = self._run(OpenAIConnector())
        assert "DRY RUN" in result.answer
        assert result.connector_id == "openai"

    def test_gemini_dry_run(self):
        result = self._run(GeminiConnector())
        assert "DRY RUN" in result.answer
        assert result.connector_id == "gemini"

    def test_local_dry_run(self):
        result = self._run(LocalConnector())
        assert "DRY RUN" in result.answer
        assert result.connector_id == "local"

    def test_mcp_returns_json(self):
        result = self._run(MCPConnector())
        data = json.loads(result.answer)
        assert data["protocol"] == "mcp"
        assert "input" in data

    def test_result_has_prompt(self):
        result = self._run(LocalConnector())
        assert len(result.prompt_used) > 0

    def test_result_has_duration(self):
        result = self._run(LocalConnector())
        assert result.duration_ms >= 0

    def test_local_custom_model(self):
        c = LocalConnector(model="mistral")
        result = self._run(c)
        assert "mistral" in result.answer

    def test_live_raises(self):
        from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
        request = ConnectorRequest(question="test", dry_run=False)
        with pytest.raises(NotImplementedError):
            ClaudeConnector()._call_model("prompt", dry_run=False)


# ── ConnectorRegistry ─────────────────────────────────────────────────────────
class TestConnectorRegistry:
    def test_build_default_has_all(self):
        reg = build_default_registry()
        ids = reg.list_ids()
        assert "claude" in ids
        assert "openai" in ids
        assert "gemini" in ids
        assert "local" in ids
        assert "mcp" in ids

    def test_get_known(self):
        reg = build_default_registry()
        c = reg.get("local")
        assert c.connector_id == "local"

    def test_get_unknown_raises(self):
        reg = ConnectorRegistry()
        with pytest.raises(KeyError):
            reg.get("nonexistent")

    def test_contains(self):
        reg = build_default_registry()
        assert "claude" in reg
        assert "unknown" not in reg

    def test_list_sorted(self):
        reg = build_default_registry()
        ids = reg.list_ids()
        assert ids == sorted(ids)

    def test_custom_register(self):
        reg = ConnectorRegistry()
        mock_conn = MagicMock()
        mock_conn.connector_id = "custom"
        reg.register(mock_conn)
        assert "custom" in reg


# ── Coverage completions ───────────────────────────────────────────────────────
class TestConnectorCoverage:
    """Targeted tests to reach 100% on remaining missed lines."""

    def _make_context_runtime(self, question="test?"):
        from surfaces.cli.runtime.context.contracts.context_package import ContextPackage
        from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
        from surfaces.cli.runtime.context.contracts.context_metadata import ContextMetadata
        mock_rt = MagicMock()
        q = ContextQuery(question=question, workspace="ws1")
        meta = ContextMetadata(build_duration_ms=2, sources_consulted=[])
        pkg = ContextPackage(query=q, workspace="ws1", timestamp="2025-01-01T00:00:00+00:00", metadata=meta)
        mock_rt.build.return_value = pkg
        return mock_rt

    # format_system() coverage for formatters that weren't tested yet
    def test_gemini_format_system(self):
        s = GeminiFormatter().format_system()
        assert len(s) > 5

    def test_local_format_system(self):
        s = LocalFormatter().format_system()
        assert "assistant" in s.lower()

    # Base connector — line 34 (repository branch)
    def test_base_connector_with_repository(self):
        """Cover line 34: repository is set → forwarded to context_runtime.build()."""
        rt = self._make_context_runtime()
        request = ConnectorRequest(
            question="test?",
            repository="my-repo",
            connector_id="local",
            dry_run=True,
        )
        result = LocalConnector().query(request, rt)
        # Verify build was called and repository kwarg was passed
        call_kwargs = rt.build.call_args[1]
        assert call_kwargs.get("repository") == "my-repo"
        assert isinstance(result, ConnectorResult)

    # LocalConnector default URL coverage (line 25 in local.py)
    def test_local_connector_default_url(self):
        c = LocalConnector()
        assert c._base_url == "http://localhost:11434"

    # Gemini/OpenAI live path raises (lines 17)
    def test_gemini_live_raises(self):
        with pytest.raises(NotImplementedError):
            GeminiConnector()._call_model("prompt", dry_run=False)

    def test_openai_live_raises(self):
        with pytest.raises(NotImplementedError):
            OpenAIConnector()._call_model("prompt", dry_run=False)

    def test_local_live_raises(self):
        with pytest.raises(NotImplementedError):
            LocalConnector()._call_model("prompt", dry_run=False)

    # Gemini format without meta sources
    def test_gemini_format_no_meta_sources(self):
        from surfaces.cli.runtime.context.contracts.context_package import ContextPackage
        from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
        from surfaces.cli.runtime.context.contracts.context_metadata import ContextMetadata
        q = ContextQuery(question="test?", workspace="ws1")
        meta = ContextMetadata(sources_consulted=[])  # empty sources
        pkg = ContextPackage(query=q, workspace="ws1", timestamp="ts", metadata=meta)
        text = GeminiFormatter().format(pkg)
        assert "QUESTION:" in text

    # Local format without meta
    def test_local_format_no_meta(self):
        from surfaces.cli.runtime.context.contracts.context_package import ContextPackage
        from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
        q = ContextQuery(question="test?", workspace="ws1")
        pkg = ContextPackage(query=q, workspace="ws1", timestamp="ts")
        text = LocalFormatter().format(pkg)
        assert "Question:" in text

