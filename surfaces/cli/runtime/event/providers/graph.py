"""GraphEventProvider produces GraphBuilt events."""
import datetime
import uuid
from typing import Any, Dict

from surfaces.cli.runtime.event.contracts.event_contract import EventContract


class GraphEventProvider:
    provider_name: str = "graph"

    def publish_event(self, event_type: str, payload: Dict[str, Any]) -> EventContract:
        return EventContract(
            event_id=f"evt_graph_{uuid.uuid4().hex[:8]}",
            type=event_type,
            source=self.provider_name,
            timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            payload=payload,
        )
