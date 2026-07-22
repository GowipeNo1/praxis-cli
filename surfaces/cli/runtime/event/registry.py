"""EventRegistry registers and manages active event subscriptions."""
from typing import Dict, List

from surfaces.cli.runtime.event.contracts.subscription_contract import SubscriptionContract


class EventRegistry:
    def __init__(self) -> None:
        self._subscriptions: Dict[str, SubscriptionContract] = {}

    def register(self, sub: SubscriptionContract) -> None:
        self._subscriptions[sub.subscriber] = sub

    def unregister(self, subscriber: str) -> None:
        if subscriber in self._subscriptions:
            del self._subscriptions[subscriber]

    def get_subscriptions(self) -> List[SubscriptionContract]:
        return list(self._subscriptions.values())
