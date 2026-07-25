"""S-R3 — telemetry actually wired, local-only, one authoritative opt-out.

Regression guards for the gate: the documented opt-out works verbatim; counters
are written locally; a test proves nothing leaves the machine; the setter and
the reader share one file.
"""
import json
import socket
from pathlib import Path

import pytest

from surfaces.cli.services.telemetry_service import TelemetryService
from surfaces.cli.services.config_service import ConfigService
from surfaces.cli.core.config import ConfigRepository


def _config_service(cfg_path: Path) -> ConfigService:
    return ConfigService(ConfigRepository(config_path=cfg_path))


# --- the documented opt-out works verbatim -------------------------------

def test_config_set_telemetry_off_alias(tmp_path):
    """`praxis config set telemetry off` — alias telemetry->telemetry_enabled,
    value 'off' accepted — writes telemetry_enabled=False."""
    cfg = tmp_path / "config.json"
    svc = _config_service(cfg)
    svc.set_value("telemetry", "off")
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["telemetry_enabled"] is False


def test_config_set_telemetry_on(tmp_path):
    cfg = tmp_path / "config.json"
    svc = _config_service(cfg)
    svc.set_value("telemetry", "off")
    svc.set_value("telemetry", "on")
    assert json.loads(cfg.read_text(encoding="utf-8"))["telemetry_enabled"] is True


def test_config_get_telemetry_alias(tmp_path):
    cfg = tmp_path / "config.json"
    svc = _config_service(cfg)
    svc.set_value("telemetry", "off")
    assert svc.get_value("telemetry") is False


# --- setter and reader share one file ------------------------------------

def test_is_enabled_reads_same_config_file_the_setter_writes(tmp_path):
    """The reader (TelemetryService.is_enabled) honours the exact file the
    setter (config set) writes — ~/.praxis/config.json, key telemetry_enabled."""
    cfg = tmp_path / "config.json"
    _config_service(cfg).set_value("telemetry", "off")
    svc = TelemetryService(data_dir=tmp_path)  # config_path defaults to data_dir/config.json
    assert svc.is_enabled() is False


def test_is_enabled_default_true(tmp_path):
    svc = TelemetryService(data_dir=tmp_path)
    assert svc.is_enabled() is True


def test_env_opt_out_still_works(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAXIS_TELEMETRY", "0")
    svc = TelemetryService(data_dir=tmp_path)
    assert svc.is_enabled() is False
    svc.record_event("build")
    assert "build" not in svc.get_metrics().get("events", {})


def test_config_off_suppresses_recording(tmp_path):
    cfg = tmp_path / "config.json"
    _config_service(cfg).set_value("telemetry", "off")
    svc = TelemetryService(data_dir=tmp_path)
    svc.record_event("build")
    svc.record_compiler_metric(files_scanned=5)
    assert not svc.telemetry_path.exists()


# --- counters written locally, via the container -------------------------

def test_container_exposes_telemetry_service():
    from surfaces.cli.app import container
    svc = container.get_telemetry_service()
    assert isinstance(svc, TelemetryService)


def test_counters_written_locally(tmp_path):
    svc = TelemetryService(data_dir=tmp_path)
    svc.record_event("build")
    svc.record_event("skill_read")
    metrics = svc.get_metrics()
    assert metrics["events"]["build"] == 1
    assert metrics["events"]["skill_read"] == 1
    assert svc.telemetry_path.parent == tmp_path


# --- nothing leaves the machine ------------------------------------------

def test_no_network_ever(tmp_path, monkeypatch):
    """Guardrail asserted by test, not intent: exercising every record path
    opens no socket."""
    def _boom(*a, **k):
        raise AssertionError("telemetry opened a socket — it must be local-only")

    monkeypatch.setattr(socket, "socket", _boom)
    svc = TelemetryService(data_dir=tmp_path)
    svc.record_event("build")
    svc.record_event("ask")
    svc.record_compiler_metric(files_scanned=10, claims=3)
    svc.record_brain_metric(graph_size=42)
    svc.record_runtime_metric(ask_latency_ms=1.0)
    svc.record_funnel_stage("daily_active")
    svc.get_metrics()
    assert svc.telemetry_path.exists()
