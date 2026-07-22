"""EventStore handles persistence and replaying of events."""
import json
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.event.contracts.event_contract import EventContract


class EventStore:
    def __init__(self, workspace_dir: Path) -> None:
        self._workspace_dir = workspace_dir
        self._events_dir = workspace_dir / "events"
        self._history_dir = workspace_dir / "history"

    def save_event(self, event: EventContract) -> None:
        self._events_dir.mkdir(parents=True, exist_ok=True)
        dest = self._events_dir / f"{event.event_id}.json"
        with open(dest, "w", encoding="utf-8") as fh:
            json.dump({
                "event_id": event.event_id,
                "type": event.type,
                "source": event.source,
                "timestamp": event.timestamp,
                "payload": event.payload,
                "correlation_id": event.correlation_id,
            }, fh, indent=2)

    def load_events(self) -> List[EventContract]:
        self._events_dir.mkdir(parents=True, exist_ok=True)
        events = []
        for path in self._events_dir.glob("*.json"):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    d = json.load(fh)
                    events.append(EventContract(
                        event_id=d["event_id"],
                        type=d["type"],
                        source=d["source"],
                        timestamp=d["timestamp"],
                        payload=d.get("payload", {}),
                        correlation_id=d.get("correlation_id", ""),
                    ))
            except Exception:
                pass
        # Order by timestamp ascending
        events.sort(key=lambda e: e.timestamp)
        return events

    def load_event_by_id(self, event_id: str) -> Any:
        self._events_dir.mkdir(parents=True, exist_ok=True)
        path = self._events_dir / f"{event_id}.json"
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as fh:
                d = json.load(fh)
                return EventContract(
                    event_id=d["event_id"],
                    type=d["type"],
                    source=d["source"],
                    timestamp=d["timestamp"],
                    payload=d.get("payload", {}),
                    correlation_id=d.get("correlation_id", ""),
                )
        except Exception:
            return None
