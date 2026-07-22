"""SubscriptionContract data model."""
from dataclasses import dataclass, field
from typing import List


@dataclass
class SubscriptionContract:
    subscriber: str
    event_types: List[str]
    priority: int = 100
    enabled: bool = True
