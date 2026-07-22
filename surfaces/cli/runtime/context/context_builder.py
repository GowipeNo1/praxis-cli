"""ContextBuilder — deterministic assembler that populates a ContextPackage."""
from __future__ import annotations
import time
from datetime import datetime, timezone
from typing import Any

from .contracts.context_query import ContextQuery
from .contracts.context_package import ContextPackage
from .contracts.context_metadata import ContextMetadata


class ContextBuilder:
    """Assembles a ContextPackage by querying each enabled runtime source.

    This is the single integration point between ContextService and the five
    lower-level runtimes (Knowledge, Memory, Policy, Workflow, Event).

    All assembly is sequential and deterministic.  Sources that fail gracefully
    return empty lists rather than raising — connectors always receive a
    well-formed package.
    """

    def build(
        self,
        query: ContextQuery,
        knowledge_runtime: Any,
        memory_runtime: Any,
        policy_runtime: Any,
        workflow_service: Any,
        event_store: Any,
    ) -> ContextPackage:
        t_start = time.perf_counter()
        sources_consulted: list = []

        knowledge: list = []
        memory: list = []
        policies: list = []
        workflows: list = []
        events: list = []

        # ── 1. Knowledge ──────────────────────────────────────────────────────
        if query.include_knowledge and knowledge_runtime is not None:
            try:
                from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
                q = QueryContract(
                    query=query.question,
                    max_results=query.knowledge_limit,
                )
                repo = query.repository or "default"
                ctx = knowledge_runtime.retrieve(repo, q)
                knowledge = ctx.results if hasattr(ctx, "results") else []
                # Serialise to plain dicts for transport
                knowledge = [
                    r if isinstance(r, dict) else (r.to_dict() if hasattr(r, "to_dict") else vars(r))
                    for r in knowledge
                ]
                sources_consulted.append("knowledge")
            except Exception:
                pass

        # ── 2. Memory ─────────────────────────────────────────────────────────
        if query.include_memory and memory_runtime is not None:
            try:
                result = memory_runtime.query(
                    workspace=query.workspace,
                    limit=query.memory_limit,
                )
                memory = [r.to_dict() for r in result.records]
                sources_consulted.append("memory")
            except Exception:
                pass

        # ── 3. Policies ───────────────────────────────────────────────────────
        if query.include_policies and policy_runtime is not None:
            try:
                repo = query.repository or "default"
                evals = policy_runtime.service.execute_policies(repo)
                policies = [
                    e if isinstance(e, dict) else (e.to_dict() if hasattr(e, "to_dict") else {
                        "policy_id": e.policy.id if hasattr(e, "policy") else "",
                        "passed": getattr(e, "passed", True),
                        "violations": len(getattr(e, "violations", [])),
                    })
                    for e in evals
                ]
                sources_consulted.append("policy")
            except Exception:
                pass

        # ── 4. Workflows ──────────────────────────────────────────────────────
        if query.include_workflows and workflow_service is not None:
            try:
                wf_list = workflow_service._store.list_workflows()
                workflows = [
                    w if isinstance(w, dict) else {
                        "id": getattr(w, "id", ""),
                        "name": getattr(w, "name", ""),
                        "tasks": len(getattr(w, "tasks", [])),
                    }
                    for w in wf_list
                ]
                sources_consulted.append("workflow")
            except Exception:
                pass

        # ── 5. Events ─────────────────────────────────────────────────────────
        if query.include_events and event_store is not None:
            try:
                all_events = event_store.load_events()
                recent = sorted(all_events, key=lambda e: e.timestamp, reverse=True)[: query.event_limit]
                events = [
                    {
                        "event_id": e.event_id,
                        "type": e.type,
                        "source": e.source,
                        "timestamp": e.timestamp,
                        "payload": e.payload,
                    }
                    for e in recent
                ]
                sources_consulted.append("event")
            except Exception:
                pass

        duration = int((time.perf_counter() - t_start) * 1000)

        metadata = ContextMetadata(
            build_duration_ms=duration,
            sources_consulted=sources_consulted,
            knowledge_count=len(knowledge),
            memory_count=len(memory),
            policy_count=len(policies),
            workflow_count=len(workflows),
            event_count=len(events),
        )

        return ContextPackage(
            query=query,
            workspace=query.workspace,
            timestamp=datetime.now(timezone.utc).isoformat(),
            knowledge=knowledge,
            memory=memory,
            policies=policies,
            workflows=workflows,
            events=events,
            metadata=metadata,
        )
