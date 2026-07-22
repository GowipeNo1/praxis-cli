"""EventDispatcher handles priorty-based sequential dispatching of events."""
import time
from typing import Any, Callable, Dict, List

from surfaces.cli.runtime.event.contracts.event_contract import EventContract
from surfaces.cli.runtime.event.contracts.event_result import EventResult
from surfaces.cli.runtime.event.registry import EventRegistry
from surfaces.cli.core.errors import EventDispatchError


class EventDispatcher:
    def __init__(self, registry: EventRegistry) -> None:
        self._registry = registry
        # Maps subscriber ID to handler callable: (event: EventContract) -> dict
        self._handlers: Dict[str, Callable[[EventContract], Dict[str, Any]]] = {}

    def register_handler(self, subscriber_id: str, handler: Callable[[EventContract], Dict[str, Any]]) -> None:
        self._handlers[subscriber_id] = handler

    def dispatch(self, event: EventContract) -> EventResult:
        start_time = time.perf_counter()
        executed = []

        # Get matching, enabled subscriptions
        subs = [
            s for s in self._registry.get_subscriptions()
            if s.enabled and (event.type in s.event_types or "*" in s.event_types)
        ]

        # Order subscriptions: priority DESC, then subscriber ID ASC
        subs.sort(key=lambda s: (-s.priority, s.subscriber))

        overall_status = "SUCCESS"
        for sub in subs:
            if sub.subscriber not in self._handlers:
                # Silently skip if no handler registered (acts as a stub/noop)
                continue

            h_start = time.perf_counter()
            try:
                handler = self._handlers[sub.subscriber]
                h_res = handler(event)
                h_dur = int((time.perf_counter() - h_start) * 1000)
                
                executed.append({
                    "subscriber": sub.subscriber,
                    "status": "SUCCESS",
                    "duration_ms": h_dur,
                    "output": h_res,
                })
            except Exception as e:
                h_dur = int((time.perf_counter() - h_start) * 1000)
                overall_status = "FAILED"
                executed.append({
                    "subscriber": sub.subscriber,
                    "status": "FAILED",
                    "duration_ms": h_dur,
                    "error": str(e),
                })
                # We do not abort the execution chain, but propagate errors
                # to the result structure for deterministic debugging

        duration = int((time.perf_counter() - start_time) * 1000)
        return EventResult(
            status=overall_status,
            duration=duration,
            handlers=executed,
            diagnostics={
                "event_id": event.event_id,
                "type": event.type,
                "subscribers_matched": len(subs),
                "subscribers_executed": len(executed),
            }
        )
