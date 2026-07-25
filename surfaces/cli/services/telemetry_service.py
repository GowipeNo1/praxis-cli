"""Telemetry Service — Privacy-first, 3-Layer Operational Metrics & Product Funnel.

Layers:
1. Compiler Metrics: files_scanned, entities_extracted, claims, relationships, compile_time_ms
2. Company Brain Metrics: graph_size, evidence_coverage, orphan_nodes, duplicate_claims
3. Runtime Metrics: ask_latency_ms, cache_hit_ratio, mcp_requests, connector_usage
4. Product Funnel: first_build_completed, first_query_executed, second_query_executed, daily_active, weekly_active

No source code, no prompts, no file contents, no tokens ever collected.
Opt-out via: `praxis config set telemetry off` or `PRAXIS_TELEMETRY=0`.
"""
from __future__ import annotations

import os
import json
import datetime
from pathlib import Path
from typing import Dict, Any, Optional


class TelemetryService:
    def __init__(self, data_dir: Path | None = None, config_path: Path | None = None) -> None:
        self.data_dir = data_dir or (Path.home() / ".praxis")
        self.telemetry_path = self.data_dir / "telemetry.json"
        # Read opt-out from the SAME file `praxis config set` writes
        # (~/.praxis/config.json). Default follows data_dir so the reader and the
        # setter never disagree — the pre-S-R3 bug was is_enabled reading a
        # cwd-local config.toml that config set never touched.
        self.config_path = config_path or (self.data_dir / "config.json")

    def is_enabled(self) -> bool:
        """Check if telemetry is enabled. Local-only opt-out, two authoritative
        surfaces both reading config.json: `praxis config set telemetry off` and
        `PRAXIS_TELEMETRY=0`."""
        if os.environ.get("PRAXIS_TELEMETRY", "").lower() in ("0", "false", "off", "no"):
            return False
        if self.config_path.exists():
            try:
                data = json.loads(self.config_path.read_text(encoding="utf-8"))
                if data.get("telemetry_enabled") is False:
                    return False
            except Exception:
                pass
        return True

    def record_compiler_metric(
        self,
        files_scanned: int = 0,
        entities_extracted: int = 0,
        claims: int = 0,
        relationships: int = 0,
        compile_time_ms: float = 0.0,
    ) -> None:
        """Record compiler operational metrics."""
        self._record_layer("compiler", {
            "files_scanned": files_scanned,
            "entities_extracted": entities_extracted,
            "claims": claims,
            "relationships": relationships,
            "compile_time_ms": compile_time_ms,
        })

    def record_brain_metric(
        self,
        graph_size: int = 0,
        evidence_coverage: float = 100.0,
        orphan_nodes: int = 0,
        duplicate_claims: int = 0,
    ) -> None:
        """Record Company Brain health metrics."""
        self._record_layer("brain", {
            "graph_size": graph_size,
            "evidence_coverage": evidence_coverage,
            "orphan_nodes": orphan_nodes,
            "duplicate_claims": duplicate_claims,
        })

    def record_runtime_metric(
        self,
        ask_latency_ms: float = 0.0,
        cache_hit: bool = True,
        mcp_request_type: str = "query",
        connector: str = "claude",
    ) -> None:
        """Record query runtime metrics."""
        self._record_layer("runtime", {
            "ask_latency_ms": ask_latency_ms,
            "cache_hit": cache_hit,
            "mcp_request_type": mcp_request_type,
            "connector": connector,
        })

    def record_funnel_stage(self, stage: str) -> None:
        """Record user adoption funnel progress."""
        if not self.is_enabled():
            return
        valid_stages = {
            "first_build_completed",
            "first_query_executed",
            "second_query_executed",
            "daily_active",
            "weekly_active"
        }
        if stage not in valid_stages:
            return

        data = self.get_metrics()
        funnel = data.get("funnel", {})
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

        if stage not in funnel:
            funnel[stage] = {"completed": True, "timestamp": now_iso, "count": 1}
        else:
            funnel[stage]["count"] += 1
            funnel[stage]["last_seen"] = now_iso

        data["funnel"] = funnel
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.telemetry_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def record_event(self, event_name: str, payload: Dict[str, Any] | None = None) -> None:
        """Record a general event counter."""
        if not self.is_enabled():
            return

        data = self.get_metrics()
        events = data.get("events", {})
        events[event_name] = events.get(event_name, 0) + 1
        data["events"] = events

        funnel = data.get("funnel", {})
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

        # Automatically derive product funnel stages
        if event_name == "build" and "first_build_completed" not in funnel:
            funnel["first_build_completed"] = {"completed": True, "timestamp": now_iso, "count": 1}
        elif event_name in ("ask", "explain"):
            q_count = events.get("ask", 0) + events.get("explain", 0)
            if q_count >= 1 and "first_query_executed" not in funnel:
                funnel["first_query_executed"] = {"completed": True, "timestamp": now_iso, "count": 1}
            if q_count >= 2 and "second_query_executed" not in funnel:
                funnel["second_query_executed"] = {"completed": True, "timestamp": now_iso, "count": q_count}

        data["funnel"] = funnel
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.telemetry_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _record_layer(self, layer: str, metrics: Dict[str, Any]) -> None:
        if not self.is_enabled():
            return
        data = self.get_metrics()
        layer_data = data.get(layer, {})
        for k, v in metrics.items():
            if isinstance(v, (int, float)):
                layer_data[k] = layer_data.get(k, 0) + v
            else:
                layer_data[k] = v
        data[layer] = layer_data
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.telemetry_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get_metrics(self) -> Dict[str, Any]:
        """Return local 3-layer operational metrics & product funnel."""
        if self.telemetry_path.exists():
            try:
                return json.loads(self.telemetry_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"events": {}, "compiler": {}, "brain": {}, "runtime": {}, "funnel": {}}
