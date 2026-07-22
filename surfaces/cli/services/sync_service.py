"""Automated Hourly Sync Service — Auto-push Company Brain every hour.

Schedules and executes automated hourly push of the Company Brain knowledge base.
Stores state in `~/.praxis/sync_state.json` or `.praxis/sync_state.json`.
"""
from __future__ import annotations

import os
import json
import time
import datetime
from pathlib import Path
from typing import Dict, Any, Optional


class SyncService:
    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or (Path.home() / ".praxis")
        self.state_file = self.data_dir / "sync_state.json"

    def get_state(self) -> Dict[str, Any]:
        """Return current sync daemon state."""
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"auto_push_enabled": True, "interval_hours": 1, "last_push_timestamp": 0.0}

    def set_auto_push(self, enabled: bool = True, interval_hours: int = 1) -> None:
        """Configure auto-push schedule."""
        state = self.get_state()
        state["auto_push_enabled"] = enabled
        state["interval_hours"] = interval_hours
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def is_auto_push_due(self) -> bool:
        """Check if an automated hourly push is due (> 3600s since last push)."""
        state = self.get_state()
        if not state.get("auto_push_enabled", True):
            return False
        interval_secs = state.get("interval_hours", 1) * 3600
        last_push = state.get("last_push_timestamp", 0.0)
        return (time.time() - last_push) >= interval_secs

    def execute_push_if_due(self) -> bool:
        """Execute automated push if 1 hour has elapsed since last push."""
        if not self.is_auto_push_due():
            return False
        return self.force_push(commit_msg="auto-sync: hourly company brain update")

    def force_push(self, commit_msg: str = "auto-sync: hourly company brain update") -> bool:
        """Execute push and update last_push_timestamp."""
        try:
            from surfaces.cli.app import container
            brain_dir = container.get_brain_dir()
            store = container.get_brain_store()

            if not (brain_dir / "manifest.json").exists():
                try:
                    from surfaces.cli.runtime.services.compiler_service import CompilerService
                    compiler = CompilerService()
                    ws_path = container.get_current_workspace_path()
                    if ws_path:
                        compiler.compile_workspace(ws_path)
                except Exception:
                    pass

            if (brain_dir / "manifest.json").exists():
                manifest = json.loads((brain_dir / "manifest.json").read_text(encoding="utf-8"))
                workspace_id = manifest["workspace"]["id"]
                result = store.push(workspace_id, brain_dir, commit_msg)

                if result.success:
                    state = self.get_state()
                    state["last_push_timestamp"] = time.time()
                    state["last_push_iso"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    self.data_dir.mkdir(parents=True, exist_ok=True)
                    self.state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
                    return True
        except Exception:
            pass
        return False
