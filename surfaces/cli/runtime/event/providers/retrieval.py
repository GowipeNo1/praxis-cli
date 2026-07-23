"""RetrievalEventProvider produces RetrievalCompleted events."""
import datetime
import uuid
from typing import Any, Dict

from surfaces.cli.runtime.event.contracts.event_contract import EventContract


class RetrievalEventProvider:
    provider_name: str = "retrieval"

    def publish_event(self, event_type: str, payload: Dict[str, Any]) -> EventContract:
        return EventContract(
            event_id=f"evt_ret_{uuid.uuid4().hex[:8]}",
            type=event_type,
            source=self.provider_name,
            timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            payload=payload,
        )
