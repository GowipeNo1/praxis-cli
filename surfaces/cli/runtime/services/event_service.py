"""EventService orchestrates subscriptions, dispatch and replay."""
from pathlib import Path
from typing import Any, Callable, Dict, List

from surfaces.cli.runtime.event.stores.event_store import EventStore
from surfaces.cli.runtime.event.registry import EventRegistry
from surfaces.cli.runtime.event.dispatcher import EventDispatcher
from surfaces.cli.runtime.event.contracts.event_contract import EventContract
from surfaces.cli.runtime.event.contracts.subscription_contract import SubscriptionContract
from surfaces.cli.runtime.event.contracts.event_result import EventResult
from surfaces.cli.core.errors import EventValidationError, EventReplayError


class EventService:
    def __init__(self, workspace_dir: Path) -> None:
        self._store = EventStore(workspace_dir)
        self._registry = EventRegistry()
        self._dispatcher = EventDispatcher(self._registry)

    def publish_event(self, event: EventContract) -> EventResult:
        self._store.save_event(event)
        return self._dispatcher.dispatch(event)

    def register_subscription(self, sub: SubscriptionContract, handler: Callable[[EventContract], Dict[str, Any]]) -> None:
        if not sub.subscriber:
            raise EventValidationError("Subscriber name cannot be empty")
        self._registry.register(sub)
        self._dispatcher.register_handler(sub.subscriber, handler)

    def unregister_subscription(self, subscriber: str) -> None:
        self._registry.unregister(subscriber)

    def replay_event(self, event_id: str) -> EventResult:
        event = self._store.load_event_by_id(event_id)
        if not event:
            raise EventReplayError(f"Event not found for replay: {event_id}")
        return self._dispatcher.dispatch(event)
