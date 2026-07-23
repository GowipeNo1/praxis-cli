"""CompilerEventProvider produces KnowledgeCompiled, IndexesBuilt events."""
import datetime
import uuid
from typing import Any, Dict

from surfaces.cli.runtime.event.contracts.event_contract import EventContract


class CompilerEventProvider:
    provider_name: str = "compiler"

    def publish_event(self, event_type: str, payload: Dict[str, Any]) -> EventContract:
        return EventContract(
            event_id=f"evt_comp_{uuid.uuid4().hex[:8]}",
            type=event_type,
            source=self.provider_name,
            timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            payload=payload,
        )
