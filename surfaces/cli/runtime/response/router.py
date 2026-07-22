"""ResponseRouter — executes routing decisions from ResponseAction list.

Conservative scope: only "remember" actions are executed immediately.
"trigger_workflow" and "evaluate_policy" are logged as intent records in Memory
so a human operator can review and approve before anything runs.
"""
from __future__ import annotations
from typing import Any, List, Optional

from surfaces.cli.runtime.response.contracts.ai_response import ResponseAction


class ResponseRouter:
    def __init__(self, memory_service: Optional[Any] = None) -> None:
        self._memory_svc = memory_service

    def route(
        self,
        actions: List[ResponseAction],
        response_text: str,
        workspace: str = "default",
    ) -> List[str]:
        """Execute routing decisions and return list of runtimes touched."""
        routed: List[str] = []
        for action in actions:
            handler = self._handlers.get(action.action_type)
            if handler:
                handler(self, action, response_text, workspace)
                routed.append(action.action_type)
        return routed

    def _handle_remember(
        self, action: ResponseAction, text: str, workspace: str
    ) -> None:
        if self._memory_svc is None:
            return
        try:
            self._memory_svc.remember(
                source="response_router",
                memory_type="OBSERVATION",
                payload={
                    "action": "remember",
                    "trigger": action.payload.get("trigger_text", ""),
                    "excerpt": text[:200],
                },
                workspace=workspace,
            )
        except Exception:
            pass

    def _handle_trigger_workflow(
        self, action: ResponseAction, text: str, workspace: str
    ) -> None:
        """Record workflow trigger intent — no execution without human approval."""
        if self._memory_svc is None:
            return
        try:
            self._memory_svc.remember(
                source="response_router",
                memory_type="OBSERVATION",
                payload={
                    "action": "trigger_workflow_intent",
                    "trigger": action.payload.get("trigger_text", ""),
                    "status": "pending_operator_approval",
                },
                workspace=workspace,
            )
        except Exception:
            pass

    def _handle_evaluate_policy(
        self, action: ResponseAction, text: str, workspace: str
    ) -> None:
        """Record policy evaluation request — no policy engine invoked without approval."""
        if self._memory_svc is None:
            return
        try:
            self._memory_svc.remember(
                source="response_router",
                memory_type="OBSERVATION",
                payload={
                    "action": "evaluate_policy_intent",
                    "trigger": action.payload.get("trigger_text", ""),
                    "status": "pending_operator_review",
                },
                workspace=workspace,
            )
        except Exception:
            pass

    _handlers = {
        "remember": _handle_remember,
        "trigger_workflow": _handle_trigger_workflow,
        "evaluate_policy": _handle_evaluate_policy,
    }
