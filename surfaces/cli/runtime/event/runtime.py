"""EventRuntime public OS API reactive nervous system."""
from typing import Any, Callable, Dict, List

from surfaces.cli.runtime.event.contracts.event_contract import EventContract
from surfaces.cli.runtime.event.contracts.subscription_contract import SubscriptionContract
from surfaces.cli.runtime.event.contracts.event_result import EventResult
from surfaces.cli.runtime.services.event_service import EventService


class EventRuntime:
    def __init__(self, service: EventService) -> None:
        self._service = service
        self._last_result: Any = None

    def publish(self, event: EventContract) -> EventResult:
        res = self._service.publish_event(event)
        self._last_result = res
        return res

    def subscribe(self, sub: SubscriptionContract, handler: Callable[[EventContract], Dict[str, Any]]) -> None:
        self._service.register_subscription(sub, handler)

    def unsubscribe(self, subscriber: str) -> None:
        self._service.unregister_subscription(subscriber)

    def replay(self, event_id: str) -> EventResult:
        return self._service.replay_event(event_id)

    def history(self) -> List[EventContract]:
        return self._service._store.load_events()

    def statistics(self) -> Dict[str, Any]:
        return {
            "active_subscriptions": len(self._service._registry.get_subscriptions()),
            "total_events_logged": len(self.history()),
        }

    def explain(self) -> Dict[str, Any]:
        if not self._last_result:
            return {}
        return self._last_result.to_dict()
