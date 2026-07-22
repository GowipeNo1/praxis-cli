"""EventContract data model."""
from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class EventContract:
    event_id: str
    type: str
    source: str
    timestamp: str
    payload: Dict[str, Any] = field(default_factory=dict)
    correlation_id: str = ""
