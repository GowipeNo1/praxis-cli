"""EventProvider Protocol interface."""
from typing import Any, Dict, Protocol

from surfaces.cli.runtime.event.contracts.event_contract import EventContract


class EventProvider(Protocol):
    provider_name: str

    def publish_event(self, event_type: str, payload: Dict[str, Any]) -> EventContract:
        """Create and publish a structured EventContract."""
        ...
