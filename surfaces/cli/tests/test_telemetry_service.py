import os
from pathlib import Path
from surfaces.cli.services.telemetry_service import TelemetryService

def test_telemetry_3layer_and_funnel(tmp_path: Path):
    svc = TelemetryService(data_dir=tmp_path)
    assert svc.is_enabled() is True

    svc.record_event("build")
    svc.record_event("explain")
    svc.record_event("ask")
    svc.record_compiler_metric(files_scanned=10, entities_extracted=5, claims=12)
    svc.record_brain_metric(graph_size=42, evidence_coverage=98.5)
    svc.record_runtime_metric(ask_latency_ms=8.5, cache_hit=True)

    metrics = svc.get_metrics()
    assert metrics["events"]["build"] == 1
    assert metrics["compiler"]["files_scanned"] == 10
    assert metrics["brain"]["graph_size"] == 42
    assert metrics["runtime"]["ask_latency_ms"] == 8.5
    
    # Derived Product Funnel Stage Verification
    funnel = metrics["funnel"]
    assert "first_build_completed" in funnel
    assert "first_query_executed" in funnel
    assert "second_query_executed" in funnel

def test_telemetry_opt_out(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("PRAXIS_TELEMETRY", "0")
    svc = TelemetryService(data_dir=tmp_path)
    assert svc.is_enabled() is False

    svc.record_event("build")
    metrics = svc.get_metrics()
    assert "build" not in metrics.get("events", {})
