"""Unit tests — ContextQuery, ContextMetadata, ContextPackage, ContextBuilder."""
import pytest
from unittest.mock import MagicMock

from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
from surfaces.cli.runtime.context.contracts.context_metadata import ContextMetadata
from surfaces.cli.runtime.context.contracts.context_package import ContextPackage
from surfaces.cli.runtime.context.context_builder import ContextBuilder


# ── ContextQuery ──────────────────────────────────────────────────────────────
class TestContextQuery:
    def test_defaults(self):
        q = ContextQuery(question="What is auth?")
        assert q.workspace == "default"
        assert q.include_knowledge is True
        assert q.include_memory is True
        assert q.include_policies is True
        assert q.include_workflows is False
        assert q.include_events is False
        assert q.memory_limit == 20
        assert q.knowledge_limit == 10

    def test_custom_values(self):
        q = ContextQuery(
            question="Where are policies violated?",
            workspace="ws1",
            include_workflows=True,
            memory_limit=5,
        )
        assert q.workspace == "ws1"
        assert q.include_workflows is True
        assert q.memory_limit == 5

    def test_question_stored(self):
        q = ContextQuery(question="hello world")
        assert q.question == "hello world"


# ── ContextMetadata ───────────────────────────────────────────────────────────
class TestContextMetadata:
    def test_defaults(self):
        m = ContextMetadata()
        assert m.build_duration_ms == 0
        assert m.sources_consulted == []
        assert m.assembly_version == "1.5.0"

    def test_to_dict(self):
        m = ContextMetadata(
            build_duration_ms=42,
            sources_consulted=["knowledge", "memory"],
            knowledge_count=3,
            memory_count=5,
        )
        d = m.to_dict()
        assert d["build_duration_ms"] == 42
        assert d["sources_consulted"] == ["knowledge", "memory"]
        assert d["knowledge_count"] == 3
        assert d["memory_count"] == 5
        assert d["assembly_version"] == "1.5.0"

    def test_all_counts(self):
        m = ContextMetadata(
            knowledge_count=1,
            memory_count=2,
            policy_count=3,
            workflow_count=4,
            event_count=5,
        )
        d = m.to_dict()
        assert d["policy_count"] == 3
        assert d["workflow_count"] == 4
        assert d["event_count"] == 5


# ── ContextPackage ────────────────────────────────────────────────────────────
class TestContextPackage:
    def _make_query(self):
        return ContextQuery(question="test?", workspace="ws1")

    def test_construction(self):
        q = self._make_query()
        pkg = ContextPackage(query=q, workspace="ws1", timestamp="2025-01-01T00:00:00+00:00")
        assert pkg.workspace == "ws1"
        assert pkg.knowledge == []
        assert pkg.memory == []
        assert pkg.policies == []

    def test_to_dict(self):
        q = self._make_query()
        pkg = ContextPackage(
            query=q,
            workspace="ws1",
            timestamp="2025-01-01T00:00:00+00:00",
            knowledge=[{"content": "auth code"}],
            memory=[{"record_id": "r1"}],
            metadata=ContextMetadata(build_duration_ms=10),
        )
        d = pkg.to_dict()
        assert d["workspace"] == "ws1"
        assert len(d["knowledge"]) == 1
        assert d["metadata"]["build_duration_ms"] == 10

    def test_to_dict_no_metadata(self):
        q = self._make_query()
        pkg = ContextPackage(query=q, workspace="ws1", timestamp="ts")
        d = pkg.to_dict()
        assert d["metadata"] == {}

    def test_empty_sources(self):
        q = self._make_query()
        pkg = ContextPackage(query=q, workspace="ws1", timestamp="ts")
        assert pkg.events == []
        assert pkg.workflows == []


# ── ContextBuilder ────────────────────────────────────────────────────────────
class TestContextBuilder:
    def _build(self, query, **overrides):
        builder = ContextBuilder()
        defaults = dict(
            knowledge_runtime=None,
            memory_runtime=None,
            policy_runtime=None,
            workflow_service=None,
            event_store=None,
        )
        defaults.update(overrides)
        return builder.build(query, **defaults)

    def test_empty_build_returns_package(self):
        q = ContextQuery(question="test?")
        pkg = self._build(q)
        assert isinstance(pkg, ContextPackage)
        assert pkg.workspace == "default"
        assert pkg.knowledge == []
        assert pkg.memory == []
        assert pkg.metadata is not None

    def test_metadata_populated(self):
        q = ContextQuery(question="test?")
        pkg = self._build(q)
        assert pkg.metadata.build_duration_ms >= 0
        assert pkg.metadata.sources_consulted == []
        assert pkg.metadata.knowledge_count == 0

    def test_memory_source_consulted(self):
        # Mock a MemoryRuntime
        mock_mem = MagicMock()
        mock_result = MagicMock()
        mock_record = MagicMock()
        mock_record.to_dict.return_value = {"record_id": "r1", "memory_type": "OBSERVATION"}
        mock_result.records = [mock_record]
        mock_mem.query.return_value = mock_result

        q = ContextQuery(question="what changed?", include_knowledge=False, include_policies=False)
        pkg = self._build(q, memory_runtime=mock_mem)

        assert "memory" in pkg.metadata.sources_consulted
        assert pkg.metadata.memory_count == 1
        assert len(pkg.memory) == 1

    def test_all_sources_disabled(self):
        q = ContextQuery(
            question="test",
            include_knowledge=False,
            include_memory=False,
            include_policies=False,
            include_workflows=False,
            include_events=False,
        )
        pkg = self._build(q)
        assert pkg.metadata.sources_consulted == []
        assert pkg.metadata.knowledge_count == 0

    def test_policy_source_consulted(self):
        mock_policy = MagicMock()
        mock_service = MagicMock()
        mock_eval = MagicMock()
        mock_eval.passed = True
        mock_eval.violations = []
        mock_policy_obj = MagicMock()
        mock_policy_obj.id = "POL001"
        mock_eval.policy = mock_policy_obj
        mock_service.execute_policies.return_value = [mock_eval]
        mock_policy.service = mock_service

        q = ContextQuery(
            question="any violations?",
            include_knowledge=False,
            include_memory=False,
        )
        pkg = self._build(q, policy_runtime=mock_policy)
        assert "policy" in pkg.metadata.sources_consulted
        assert pkg.metadata.policy_count == 1

    def test_event_source_consulted(self):
        mock_store = MagicMock()
        mock_event = MagicMock()
        mock_event.event_id = "evt1"
        mock_event.type = "FileCreated"
        mock_event.source = "filesystem"
        mock_event.timestamp = "2025-01-01T00:00:00"
        mock_event.payload = {}
        mock_store.load_events.return_value = [mock_event]

        q = ContextQuery(
            question="what events?",
            include_knowledge=False,
            include_memory=False,
            include_policies=False,
            include_events=True,
        )
        pkg = self._build(q, event_store=mock_store)
        assert "event" in pkg.metadata.sources_consulted
        assert pkg.metadata.event_count == 1

    def test_workflow_source_consulted(self):
        mock_svc = MagicMock()
        mock_wf = MagicMock()
        mock_wf.id = "wf1"
        mock_wf.name = "Deploy"
        mock_wf.tasks = [1, 2]
        mock_svc._store.list_workflows.return_value = [mock_wf]

        q = ContextQuery(
            question="active workflows?",
            include_knowledge=False,
            include_memory=False,
            include_policies=False,
            include_workflows=True,
        )
        pkg = self._build(q, workflow_service=mock_svc)
        assert "workflow" in pkg.metadata.sources_consulted
        assert pkg.metadata.workflow_count == 1

    def test_graceful_failure_does_not_raise(self):
        """A broken runtime should produce an empty section, not an exception."""
        mock_mem = MagicMock()
        mock_mem.query.side_effect = RuntimeError("DB exploded")

        q = ContextQuery(question="test?", include_knowledge=False, include_policies=False)
        pkg = self._build(q, memory_runtime=mock_mem)
        # memory section is empty, no exception raised
        assert pkg.memory == []
        assert "memory" not in pkg.metadata.sources_consulted

    def test_timestamp_set(self):
        q = ContextQuery(question="ts test?")
        pkg = self._build(q)
        assert "+" in pkg.timestamp or "Z" in pkg.timestamp or len(pkg.timestamp) > 10


# ── ContextBuilder — coverage completions ─────────────────────────────────────
class TestContextBuilderCoverage:
    def _build(self, query, **overrides):
        from surfaces.cli.runtime.context.context_builder import ContextBuilder
        builder = ContextBuilder()
        defaults = dict(
            knowledge_runtime=None,
            memory_runtime=None,
            policy_runtime=None,
            workflow_service=None,
            event_store=None,
        )
        defaults.update(overrides)
        return builder.build(query, **defaults)

    def test_knowledge_source_consulted(self):
        """Cover lines 43-59: the full knowledge retrieval path."""
        mock_kr = MagicMock()
        mock_ctx = MagicMock()
        mock_result = MagicMock()
        mock_result.to_dict.return_value = {"content": "auth code", "score": 0.9}
        mock_ctx.results = [mock_result]
        mock_kr.retrieve.return_value = mock_ctx

        q = ContextQuery(
            question="auth?",
            include_memory=False,
            include_policies=False,
            repository="my-repo",
        )
        pkg = self._build(q, knowledge_runtime=mock_kr)
        assert "knowledge" in pkg.metadata.sources_consulted
        assert pkg.metadata.knowledge_count == 1

    def test_knowledge_dict_result_pass_through(self):
        """Cover serialisation branch where result is already a dict."""
        mock_kr = MagicMock()
        mock_ctx = MagicMock()
        mock_ctx.results = [{"content": "already a dict"}]
        mock_kr.retrieve.return_value = mock_ctx

        q = ContextQuery(question="test?", include_memory=False, include_policies=False)
        pkg = self._build(q, knowledge_runtime=mock_kr)
        assert pkg.knowledge[0]["content"] == "already a dict"

    def test_knowledge_failure_graceful(self):
        """Cover lines 58-59: knowledge try/except graceful fallback."""
        mock_kr = MagicMock()
        mock_kr.retrieve.side_effect = RuntimeError("index offline")

        q = ContextQuery(question="test?", include_memory=False, include_policies=False)
        pkg = self._build(q, knowledge_runtime=mock_kr)
        assert pkg.knowledge == []
        assert "knowledge" not in pkg.metadata.sources_consulted

    def test_policy_failure_graceful(self):
        """Cover lines 87-88: policy try/except graceful fallback."""
        mock_policy = MagicMock()
        mock_policy.service.execute_policies.side_effect = RuntimeError("policy db down")

        q = ContextQuery(question="test?", include_knowledge=False, include_memory=False)
        pkg = self._build(q, policy_runtime=mock_policy)
        assert pkg.policies == []
        assert "policy" not in pkg.metadata.sources_consulted

    def test_workflow_failure_graceful(self):
        """Cover lines 103-104: workflow try/except graceful fallback."""
        mock_svc = MagicMock()
        mock_svc._store.list_workflows.side_effect = RuntimeError("workflow store corrupt")

        q = ContextQuery(
            question="test?",
            include_knowledge=False,
            include_memory=False,
            include_policies=False,
            include_workflows=True,
        )
        pkg = self._build(q, workflow_service=mock_svc)
        assert pkg.workflows == []
        assert "workflow" not in pkg.metadata.sources_consulted

    def test_event_failure_graceful(self):
        """Cover lines 122-123: event try/except graceful fallback."""
        mock_store = MagicMock()
        mock_store.load_events.side_effect = RuntimeError("event store offline")

        q = ContextQuery(
            question="test?",
            include_knowledge=False,
            include_memory=False,
            include_policies=False,
            include_events=True,
        )
        pkg = self._build(q, event_store=mock_store)
        assert pkg.events == []
        assert "event" not in pkg.metadata.sources_consulted

    def test_knowledge_ctx_without_results_attr(self):
        """Cover line 51: ctx has no 'results' attribute, fallback to []."""
        mock_kr = MagicMock()
        mock_ctx = MagicMock(spec=[])   # no 'results' attribute
        mock_kr.retrieve.return_value = mock_ctx

        q = ContextQuery(question="test?", include_memory=False, include_policies=False)
        pkg = self._build(q, knowledge_runtime=mock_kr)
        assert pkg.knowledge == []
        # source still not consulted since list is empty but append happens regardless
        # (sources_consulted.append happens after knowledge is set)

    def test_policy_dict_pass_through(self):
        """Cover policy path when eval result is already a dict."""
        mock_policy = MagicMock()
        mock_policy.service.execute_policies.return_value = [
            {"policy_id": "P001", "passed": True, "violations": 0}
        ]

        q = ContextQuery(question="test?", include_knowledge=False, include_memory=False)
        pkg = self._build(q, policy_runtime=mock_policy)
        assert pkg.policies[0]["policy_id"] == "P001"

