"""Tests for EventService, EventStore and EventRuntime integration."""
import pytest
from pathlib import Path
from unittest.mock import MagicMock

from surfaces.cli.runtime.event.contracts.event_contract import EventContract
from surfaces.cli.runtime.event.contracts.subscription_contract import SubscriptionContract
from surfaces.cli.runtime.services.event_service import EventService
from surfaces.cli.runtime.event.runtime import EventRuntime
from surfaces.cli.core.errors import EventValidationError, EventReplayError


def setup_service(tmp_path):
    svc = EventService(tmp_path)
    runtime = EventRuntime(svc)
    return runtime, svc


class TestEventService:
    def test_publish_subscribe_lifecycle(self, tmp_path):
        runtime, svc = setup_service(tmp_path)

        calls = []
        sub = SubscriptionContract("sub1", ["FileCreated"])
        runtime.subscribe(sub, lambda e: calls.append(e.payload["file"]))

        evt = EventContract("evt1", "FileCreated", "fs", "2026-07-19T00:00:00Z", {"file": "main.py"})
        res = runtime.publish(evt)

        assert res.status == "SUCCESS"
        assert len(calls) == 1
        assert calls[0] == "main.py"

        # Check diagnostics
        assert runtime.explain()["status"] == "SUCCESS"
        stats = runtime.statistics()
        assert stats["active_subscriptions"] == 1
        assert stats["total_events_logged"] == 1

        # Unsubscribe
        runtime.unsubscribe("sub1")
        assert len(runtime._service._registry.get_subscriptions()) == 0

    def test_replay_not_found(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        with pytest.raises(EventReplayError):
            runtime.replay("ghost")

    def test_replay_success(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        evt = EventContract("evt1", "FileCreated", "fs", "ts", {"file": "main.py"})
        runtime.publish(evt)

        calls = []
        sub = SubscriptionContract("sub1", ["FileCreated"])
        runtime.subscribe(sub, lambda e: calls.append(e.payload["file"]))

        res = runtime.replay("evt1")
        assert res.status == "SUCCESS"
        assert len(calls) == 1

    def test_subscriber_error_propagation(self, tmp_path):
        runtime, svc = setup_service(tmp_path)

        sub = SubscriptionContract("sub1", ["FileCreated"])
        def bad_handler(e):
            raise ValueError("boom")
        runtime.subscribe(sub, bad_handler)

        evt = EventContract("evt1", "FileCreated", "fs", "ts")
        res = runtime.publish(evt)
        assert res.status == "FAILED"
        assert "boom" in res.handlers[0]["error"]

    def test_store_corrupted_event(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        evt_dir = tmp_path / "events"
        evt_dir.mkdir(parents=True, exist_ok=True)
        (evt_dir / "bad.json").write_text("corrupted", encoding="utf-8")
        
        assert len(runtime.history()) == 0
        assert svc._store.load_event_by_id("bad") is None

    def test_subscription_validation(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        sub = SubscriptionContract("", ["*"])
        with pytest.raises(EventValidationError):
            runtime.subscribe(sub, lambda e: {})

    def test_providers_execution(self):
        from surfaces.cli.runtime.event.providers.filesystem import FilesystemEventProvider
        from surfaces.cli.runtime.event.providers.git import GitEventProvider
        from surfaces.cli.runtime.event.providers.compiler import CompilerEventProvider
        from surfaces.cli.runtime.event.providers.workflow import WorkflowEventProvider
        from surfaces.cli.runtime.event.providers.policy import PolicyEventProvider
        from surfaces.cli.runtime.event.providers.retrieval import RetrievalEventProvider
        from surfaces.cli.runtime.event.providers.graph import GraphEventProvider

        p1 = FilesystemEventProvider().publish_event("FileCreated", {})
        assert p1.source == "filesystem"

        p2 = GitEventProvider().publish_event("BranchChanged", {})
        assert p2.source == "git"

        p3 = CompilerEventProvider().publish_event("IndexesBuilt", {})
        assert p3.source == "compiler"

        p4 = WorkflowEventProvider().publish_event("WorkflowCompleted", {})
        assert p4.source == "workflow"

        p5 = PolicyEventProvider().publish_event("PolicyEvaluated", {})
        assert p5.source == "policy"

        p6 = RetrievalEventProvider().publish_event("RetrievalCompleted", {})
        assert p6.source == "retrieval"

        p7 = GraphEventProvider().publish_event("GraphBuilt", {})
        assert p7.source == "graph"
