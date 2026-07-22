"""ContextService — orchestrates ContextBuilder and tracks build statistics."""
from __future__ import annotations
import json
import time
from pathlib import Path
from typing import Any, Dict, Optional

from surfaces.cli.runtime.context.context_builder import ContextBuilder
from surfaces.cli.runtime.context.contracts.context_query import ContextQuery
from surfaces.cli.runtime.context.contracts.context_package import ContextPackage


_RENDER_SEPARATOR = "\n" + "─" * 60 + "\n"


class ContextService:
    """Orchestrates assembly and rendering; tracks per-session statistics.

    Args:
        knowledge_runtime: KnowledgeRuntime instance (or None for tests).
        memory_runtime:    MemoryRuntime instance (or None for tests).
        policy_runtime:    PolicyRuntime instance (or None for tests).
        workflow_service:  WorkflowService instance (or None for tests).
        event_store:       EventStore instance (or None for tests).
        workspace:         Active workspace name.
        memory_service:    MemoryService for self-recording build executions.
    """

    def __init__(
        self,
        knowledge_runtime: Any,
        memory_runtime: Any,
        policy_runtime: Any,
        workflow_service: Any,
        event_store: Any,
        workspace: str = "default",
        memory_service: Any = None,
    ) -> None:
        self._knowledge = knowledge_runtime
        self._memory = memory_runtime
        self._policy = policy_runtime
        self._workflow = workflow_service
        self._events = event_store
        self._workspace = workspace
        self._memory_svc = memory_service
        self._builder = ContextBuilder()

        # Session-level stats
        self._total_builds = 0
        self._total_duration_ms = 0

    # ── primary ───────────────────────────────────────────────────────────────
    def build(self, query: ContextQuery) -> ContextPackage:
        """Assemble and return a ContextPackage. Records the build in Memory."""
        package = self._builder.build(
            query,
            knowledge_runtime=self._knowledge,
            memory_runtime=self._memory,
            policy_runtime=self._policy,
            workflow_service=self._workflow,
            event_store=self._events,
        )

        self._total_builds += 1
        self._total_duration_ms += package.metadata.build_duration_ms if package.metadata else 0

        # Write build execution to Memory (if service available)
        if self._memory_svc is not None:
            try:
                self._memory_svc.remember(
                    source="context",
                    memory_type="EXECUTION",
                    payload={
                        "question": query.question,
                        "sources_consulted": package.metadata.sources_consulted if package.metadata else [],
                        "knowledge_count": package.metadata.knowledge_count if package.metadata else 0,
                        "memory_count": package.metadata.memory_count if package.metadata else 0,
                        "policy_count": package.metadata.policy_count if package.metadata else 0,
                        "build_duration_ms": package.metadata.build_duration_ms if package.metadata else 0,
                    },
                    workspace=self._workspace,
                )
            except Exception:
                pass

        return package

    # ── rendering (DEPRECATED) ────────────────────────────────────────────────
    def render_text(self, package: ContextPackage) -> str:
        """Produce a human-readable text rendering of the package.

        .. deprecated:: v1.6.0 (Sprint 45)
            Prompt formatting is a connector concern, not an OS concern.
            Use a ``PromptFormatter`` from the Connector Runtime instead::

                from surfaces.cli.runtime.connector.formatters.local import LocalFormatter
                text = LocalFormatter().format(package)

            This method is retained for backward compatibility and will be
            removed in a future cleanup sprint.
        """
        parts = [f"# Context Assembly\n**Question:** {package.query.question}\n"]

        if package.knowledge:
            parts.append("## Knowledge")
            for i, item in enumerate(package.knowledge, 1):
                chunk = item.get("content", item.get("text", str(item)))[:300]
                score = item.get("score", "")
                parts.append(f"{i}. {chunk}" + (f" [score={score:.3f}]" if score else ""))

        if package.memory:
            parts.append("## Recent Memory")
            for rec in package.memory[:5]:
                ts = rec.get("timestamp", "")[:19]
                mtype = rec.get("memory_type", "")
                source = rec.get("source", "")
                parts.append(f"- [{mtype}] {source} @ {ts}")

        if package.policies:
            parts.append("## Policy State")
            for p in package.policies:
                pid = p.get("policy_id", p.get("id", "?"))
                passed = p.get("passed", True)
                viols = p.get("violations", 0)
                status = "✓ PASS" if passed else f"✗ FAIL ({viols} violations)"
                parts.append(f"- {pid}: {status}")

        if package.workflows:
            parts.append("## Active Workflows")
            for w in package.workflows:
                parts.append(f"- {w.get('id', '?')} ({w.get('tasks', 0)} tasks)")

        if package.events:
            parts.append("## Recent Events")
            for e in package.events[:5]:
                ts = e.get("timestamp", "")[:19]
                etype = e.get("type", "")
                src = e.get("source", "")
                parts.append(f"- [{etype}] {src} @ {ts}")

        meta = package.metadata
        if meta:
            parts.append(
                f"\n---\n*Context assembled from: {', '.join(meta.sources_consulted) or 'none'} "
                f"in {meta.build_duration_ms}ms*"
            )

        return _RENDER_SEPARATOR.join(parts)

    # ── statistics ────────────────────────────────────────────────────────────
    def summary(self) -> Dict:
        avg = (self._total_duration_ms // self._total_builds) if self._total_builds else 0
        return {
            "total_builds": self._total_builds,
            "total_duration_ms": self._total_duration_ms,
            "avg_duration_ms": avg,
            "workspace": self._workspace,
        }
