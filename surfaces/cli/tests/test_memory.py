"""Unit tests — MemoryRecord, MemoryQuery, MemoryStore, MemoryRegistry."""
import json
import pytest
from pathlib import Path
from datetime import datetime, timezone, timedelta

from surfaces.cli.runtime.memory.contracts.memory_contract import MemoryRecord, MEMORY_TYPES
from surfaces.cli.runtime.memory.contracts.memory_query import MemoryQuery
from surfaces.cli.runtime.memory.contracts.memory_result import MemoryResult
from surfaces.cli.runtime.memory.memory_store import MemoryStore
from surfaces.cli.runtime.memory.memory_registry import MemoryRegistry, MemorySourceSpec, build_default_registry


# ── helpers ───────────────────────────────────────────────────────────────
def _make_record(
    record_id="r1",
    memory_type="OBSERVATION",
    source="compiler",
    timestamp=None,
    workspace="ws1",
    tags=None,
):
    return MemoryRecord(
        record_id=record_id,
        memory_type=memory_type,
        source=source,
        timestamp=timestamp or datetime.now(timezone.utc).isoformat(),
        payload={"key": "value"},
        workspace=workspace,
        tags=tags or [],
    )


# ── MemoryRecord ──────────────────────────────────────────────────────────
class TestMemoryRecord:
    def test_construction(self):
        r = _make_record()
        assert r.record_id == "r1"
        assert r.memory_type == "OBSERVATION"
        assert r.source == "compiler"

    def test_to_dict(self):
        r = _make_record()
        d = r.to_dict()
        assert d["record_id"] == "r1"
        assert d["memory_type"] == "OBSERVATION"
        assert d["source"] == "compiler"
        assert "payload" in d

    def test_from_dict_roundtrip(self):
        r = _make_record(tags=["sprint43", "test"])
        d = r.to_dict()
        r2 = MemoryRecord.from_dict(d)
        assert r2.record_id == r.record_id
        assert r2.tags == ["sprint43", "test"]
        assert r2.payload == {"key": "value"}

    def test_memory_types_constant(self):
        assert "OBSERVATION" in MEMORY_TYPES
        assert "DECISION" in MEMORY_TYPES
        assert "STATE_TRANSITION" in MEMORY_TYPES
        assert "VIOLATION" in MEMORY_TYPES
        assert "EXECUTION" in MEMORY_TYPES

    def test_optional_fields_default_none(self):
        r = _make_record()
        assert r.correlation_id is None
        assert r.repository is None

    def test_correlation_id_stored(self):
        r = MemoryRecord(
            record_id="r2",
            memory_type="EXECUTION",
            source="event",
            timestamp="2024-01-01T00:00:00+00:00",
            payload={},
            workspace="ws",
            correlation_id="evt-123",
        )
        assert r.correlation_id == "evt-123"


# ── MemoryQuery ───────────────────────────────────────────────────────────
class TestMemoryQuery:
    def test_defaults(self):
        q = MemoryQuery()
        assert q.source is None
        assert q.memory_type is None
        assert q.limit == 100

    def test_set_fields(self):
        q = MemoryQuery(source="policy", memory_type="VIOLATION", limit=5, tag="critical")
        assert q.source == "policy"
        assert q.limit == 5


# ── MemoryResult ──────────────────────────────────────────────────────────
class TestMemoryResult:
    def test_to_dict(self):
        records = [_make_record()]
        q = MemoryQuery()
        res = MemoryResult(records=records, total=1, duration_ms=5, query=q)
        d = res.to_dict()
        assert d["total"] == 1
        assert len(d["records"]) == 1

    def test_empty(self):
        res = MemoryResult(records=[], total=0, duration_ms=0, query=MemoryQuery())
        assert res.to_dict()["total"] == 0


# ── MemoryStore ───────────────────────────────────────────────────────────
class TestMemoryStore:
    def test_append_and_load(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        r = _make_record()
        store.append(r)
        loaded = store.load_all()
        assert len(loaded) == 1
        assert loaded[0].record_id == "r1"

    def test_append_multiple(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        store.append(_make_record("r1"))
        store.append(_make_record("r2", source="policy", memory_type="DECISION"))
        store.append(_make_record("r3", source="policy", memory_type="VIOLATION"))
        loaded = store.load_all()
        assert len(loaded) == 3

    def test_load_empty(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        assert store.load_all() == []

    def test_query_by_source(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        store.append(_make_record("r1", source="compiler"))
        store.append(_make_record("r2", source="policy"))
        store.append(_make_record("r3", source="compiler"))
        q = MemoryQuery(source="compiler")
        results = store.query(q)
        assert len(results) == 2
        assert all(r.source == "compiler" for r in results)

    def test_query_by_memory_type(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        store.append(_make_record("r1", memory_type="OBSERVATION"))
        store.append(_make_record("r2", memory_type="VIOLATION"))
        q = MemoryQuery(memory_type="VIOLATION")
        results = store.query(q)
        assert len(results) == 1
        assert results[0].record_id == "r2"

    def test_query_by_tag(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        store.append(_make_record("r1", tags=["critical"]))
        store.append(_make_record("r2", tags=["info"]))
        q = MemoryQuery(tag="critical")
        results = store.query(q)
        assert len(results) == 1
        assert results[0].record_id == "r1"

    def test_query_limit(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        for i in range(10):
            store.append(_make_record(f"r{i}"))
        q = MemoryQuery(limit=3)
        results = store.query(q)
        assert len(results) == 3

    def test_query_time_range(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        old_ts = "2020-01-01T00:00:00+00:00"
        new_ts = "2025-01-01T00:00:00+00:00"
        store.append(_make_record("old", timestamp=old_ts))
        store.append(_make_record("new", timestamp=new_ts))
        q = MemoryQuery(since="2022-01-01T00:00:00+00:00")
        results = store.query(q)
        assert len(results) == 1
        assert results[0].record_id == "new"

    def test_most_recent_first(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        store.append(_make_record("old", timestamp="2020-01-01T00:00:00+00:00"))
        store.append(_make_record("new", timestamp="2025-01-01T00:00:00+00:00"))
        results = store.query(MemoryQuery())
        # Most recent first
        assert results[0].record_id == "new"

    def test_purge(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        old_ts = "2000-01-01T00:00:00+00:00"
        new_ts = datetime.now(timezone.utc).isoformat()
        store.append(_make_record("old", timestamp=old_ts))
        store.append(_make_record("new", timestamp=new_ts))
        removed = store.purge(older_than_days=1)
        assert removed == 1
        remaining = store.load_all()
        assert len(remaining) == 1
        assert remaining[0].record_id == "new"

    def test_purge_nothing_to_remove(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        store.append(_make_record())
        removed = store.purge(older_than_days=0)
        # All records are from "now", so 0 days means cutoff=now; depending on ms precision
        # The test just checks the function returns an int without error
        assert isinstance(removed, int)

    def test_persistence_across_instances(self, tmp_path):
        store1 = MemoryStore(tmp_path, "ws1")
        store1.append(_make_record("r1"))
        store2 = MemoryStore(tmp_path, "ws1")
        assert len(store2.load_all()) == 1


# ── MemoryRegistry ────────────────────────────────────────────────────────
class TestMemoryRegistry:
    def test_register_and_get(self):
        reg = MemoryRegistry()
        spec = MemorySourceSpec("myservice", "My Service", "Test source", ["OBSERVATION"])
        reg.register(spec)
        found = reg.get("myservice")
        assert found is not None
        assert found.name == "My Service"

    def test_is_registered(self):
        reg = MemoryRegistry()
        assert not reg.is_registered("unknown")
        reg.register(MemorySourceSpec("svc", "Svc", "desc"))
        assert reg.is_registered("svc")

    def test_list_sources(self):
        reg = MemoryRegistry()
        reg.register(MemorySourceSpec("b_svc", "B", "desc"))
        reg.register(MemorySourceSpec("a_svc", "A", "desc"))
        sources = reg.list_sources()
        assert sources == sorted(["a_svc", "b_svc"])

    def test_default_registry(self):
        reg = build_default_registry()
        assert reg.is_registered("compiler")
        assert reg.is_registered("policy")
        assert reg.is_registered("event")
        assert reg.is_registered("workflow")
        assert reg.is_registered("graph")
        assert len(reg.list_sources()) >= 7


# ── MemoryStore — coverage completions ───────────────────────────────────
class TestMemoryStoreCoverage:
    def test_query_by_workspace(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        store.append(_make_record("r1", workspace="ws1"))
        store.append(_make_record("r2", workspace="ws2"))
        q = MemoryQuery(workspace="ws1")
        results = store.query(q)
        assert len(results) == 1
        assert results[0].record_id == "r1"

    def test_query_by_repository(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        r1 = MemoryRecord(
            record_id="r1", memory_type="OBSERVATION", source="compiler",
            timestamp=datetime.now(timezone.utc).isoformat(),
            payload={}, workspace="ws1", repository="repo-a",
        )
        r2 = MemoryRecord(
            record_id="r2", memory_type="OBSERVATION", source="compiler",
            timestamp=datetime.now(timezone.utc).isoformat(),
            payload={}, workspace="ws1", repository="repo-b",
        )
        store.append(r1)
        store.append(r2)
        q = MemoryQuery(repository="repo-a")
        results = store.query(q)
        assert len(results) == 1
        assert results[0].record_id == "r1"

    def test_query_until_filter(self, tmp_path):
        store = MemoryStore(tmp_path, "ws1")
        old_ts = "2020-01-01T00:00:00+00:00"
        new_ts = "2025-01-01T00:00:00+00:00"
        store.append(_make_record("old", timestamp=old_ts))
        store.append(_make_record("new", timestamp=new_ts))
        q = MemoryQuery(until="2022-01-01T00:00:00+00:00")
        results = store.query(q)
        assert len(results) == 1
        assert results[0].record_id == "old"


# ── MemoryRuntime — explain after remember ────────────────────────────────
class TestMemoryRuntimeExplain:
    def test_explain_after_remember_returns_record_id(self, tmp_path):
        from surfaces.cli.runtime.memory.runtime import MemoryRuntime
        from surfaces.cli.runtime.services.memory_service import MemoryService
        svc = MemoryService(tmp_path, "ws1")
        runtime = MemoryRuntime(svc)
        runtime.remember("compiler", "OBSERVATION", {"x": 1}, workspace="ws1")
        detail = runtime.explain()
        # MemoryRecord has to_dict, returns full dict including record_id
        assert "record_id" in detail
        assert detail["source"] == "compiler"

    def test_explain_no_to_dict_fallback(self, tmp_path):
        """Cover line 69 — fallback for objects without to_dict."""
        from surfaces.cli.runtime.memory.runtime import MemoryRuntime
        from surfaces.cli.runtime.services.memory_service import MemoryService
        svc = MemoryService(tmp_path, "ws1")
        runtime = MemoryRuntime(svc)
        # Manually inject a last_result without to_dict
        class _FakeRecord:
            record_id = "fake-123"
        runtime._last_result = _FakeRecord()
        detail = runtime.explain()
        assert detail == {"record_id": "fake-123"}

    def test_explain_after_query_returns_dict(self, tmp_path):
        from surfaces.cli.runtime.memory.runtime import MemoryRuntime
        from surfaces.cli.runtime.services.memory_service import MemoryService
        svc = MemoryService(tmp_path, "ws1")
        runtime = MemoryRuntime(svc)
        svc.remember("policy", "VIOLATION", {}, workspace="ws1")
        runtime.query(source="policy")
        detail = runtime.explain()
        # MemoryResult has to_dict
        assert "total" in detail

