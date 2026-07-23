"""GitEventProvider produces BranchChanged events."""
import datetime
import uuid
from typing import Any, Dict

from surfaces.cli.runtime.event.contracts.event_contract import EventContract


class GitEventProvider:
    provider_name: str = "git"

    def publish_event(self, event_type: str, payload: Dict[str, Any]) -> EventContract:
        return EventContract(
            event_id=f"evt_git_{uuid.uuid4().hex[:8]}",
            type=event_type,
            source=self.provider_name,
            timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            payload=payload,
        )
