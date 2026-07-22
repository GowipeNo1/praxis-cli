"""Tests for Event contracts, priority dispatching, payload validation and replay."""
import pytest
from pathlib import Path

from surfaces.cli.runtime.event.contracts.event_contract import EventContract
from surfaces.cli.runtime.event.contracts.subscription_contract import SubscriptionContract
from surfaces.cli.runtime.event.contracts.event_result import EventResult
from surfaces.cli.runtime.event.registry import EventRegistry
from surfaces.cli.runtime.event.dispatcher import EventDispatcher
from surfaces.cli.core.errors import EventValidationError, EventReplayError


class TestEventContracts:
    def test_contracts(self):
        e = EventContract("evt1", "FileCreated", "filesystem", "timestamp")
        assert e.event_id == "evt1"

        sub = SubscriptionContract("sub1", ["FileCreated"])
        assert sub.subscriber == "sub1"

        res = EventResult("SUCCESS", 10, [], {})
        assert res.to_dict()["status"] == "SUCCESS"


class TestDispatcherPriority:
    def test_priority_sorting(self):
        reg = EventRegistry()
        disp = EventDispatcher(reg)

        # High priority sub
        sub_high = SubscriptionContract("sub_high", ["*"], priority=500)
        # Low priority sub
        sub_low = SubscriptionContract("sub_low", ["*"], priority=100)
        # Default priority sub
        sub_def = SubscriptionContract("sub_def", ["*"], priority=100)

        reg.register(sub_low)
        reg.register(sub_high)
        reg.register(sub_def)

        # Register handlers
        order = []
        disp.register_handler("sub_high", lambda e: order.append("high"))
        disp.register_handler("sub_low", lambda e: order.append("low"))
        disp.register_handler("sub_def", lambda e: order.append("def"))

        event = EventContract("evt1", "FileCreated", "fs", "ts")
        res = disp.dispatch(event)

        assert res.status == "SUCCESS"
        # Priority order: sub_high (500), sub_def (100, alphabetical first), sub_low (100)
        assert order == ["high", "def", "low"]
