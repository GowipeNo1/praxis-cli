"""ResponseService — orchestrates the full OS response pipeline."""
from __future__ import annotations
import time
from collections import defaultdict
from typing import Any, Dict, Optional

from surfaces.cli.runtime.response.contracts.ai_response import (
    AIResponse, ResponseClass,
)
from surfaces.cli.runtime.response.contracts.response_query import ResponseQuery
from surfaces.cli.runtime.response.validator import ResponseValidator
from surfaces.cli.runtime.response.parser import ResponseParser
from surfaces.cli.runtime.response.confidence import ConfidenceScorer
from surfaces.cli.runtime.response.classifier import ResponseClassifier
from surfaces.cli.runtime.response.router import ResponseRouter
from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest


class ResponseService:
    """Wires the full pipeline: connector → validate → parse → score → classify → route.

    Args:
        connector_runtime:  ConnectorRuntime instance (Sprint 45).
        memory_service:     MemoryService for recording executions (optional).
    """

    def __init__(
        self,
        connector_runtime: Any,
        memory_service: Optional[Any] = None,
    ) -> None:
        self._connector = connector_runtime
        self._memory_svc = memory_service
        self._validator = ResponseValidator()
        self._parser = ResponseParser()
        self._scorer = ConfidenceScorer()
        self._classifier = ResponseClassifier()
        self._router = ResponseRouter(memory_service)

        # Session statistics
        self._total = 0
        self._by_class: Dict[str, int] = defaultdict(int)
        self._total_duration_ms = 0

    # ── primary ───────────────────────────────────────────────────────────────
    def process(self, query: ResponseQuery) -> AIResponse:
        """Run a question through the full OS response pipeline."""
        t_start = time.perf_counter()

        # 1. Dispatch through ConnectorRuntime
        connector_request = ConnectorRequest(
            question=query.question,
            workspace=query.workspace,
            repository=query.repository,
            connector_id=query.connector_id,
            dry_run=query.dry_run,
            context_query_kwargs=query.context_query_kwargs,
        )
        connector_result = self._connector.query(connector_request)
        raw_text = connector_result.answer

        # 2. Validate
        valid = self._validator.validate(raw_text)
        error_hint = None if valid else self._validator.extract_error(raw_text)

        # 3. Parse (only if valid)
        if valid:
            # Build a minimal context proxy from the connector's context_summary
            # The full ContextPackage is not re-fetched — we use the summary for citations
            context_proxy = _ContextProxy(connector_result.context_summary)
            citations   = self._parser.parse_citations(raw_text, context_proxy)
            actions     = self._parser.parse_actions(raw_text)
            structured  = self._parser.parse_structured(raw_text)
            answer      = self._parser.clean_answer(raw_text)
        else:
            citations, actions, structured = [], [], {}
            answer = raw_text

        # 4. Score confidence
        confidence = self._scorer.score(raw_text)

        # 5. Classify
        classification = self._classifier.classify(
            valid, confidence, actions, query.confidence_threshold
        )

        # 6. Route (if enabled and there are actions)
        routed_to: list = []
        if query.enable_routing and actions:
            routed_to = self._router.route(actions, answer, query.workspace)

        duration = int((time.perf_counter() - t_start) * 1000)

        # 7. Build AIResponse
        response = AIResponse(
            raw_text=raw_text,
            answer=answer,
            confidence=confidence,
            connector_id=connector_result.connector_id,
            model=connector_result.model,
            question=query.question,
            duration_ms=duration,
            dry_run=query.dry_run,
            citations=citations,
            actions=actions,
            structured_data=structured,
            classification=classification,
            routed_to=routed_to,
            metadata={
                "valid": valid,
                "error_hint": error_hint,
                "connector_duration_ms": connector_result.duration_ms,
                "formatter": connector_result.metadata.get("formatter", ""),
            },
        )

        # 8. Track statistics
        self._total += 1
        self._by_class[classification.value] += 1
        self._total_duration_ms += duration

        # 9. Record to memory
        if self._memory_svc is not None:
            try:
                self._memory_svc.remember(
                    source="response",
                    memory_type="EXECUTION",
                    payload={
                        "question": query.question[:200],
                        "connector_id": connector_result.connector_id,
                        "classification": classification.value,
                        "confidence": confidence,
                        "actions": [a.action_type for a in actions],
                        "routed_to": routed_to,
                        "dry_run": query.dry_run,
                    },
                    workspace=query.workspace,
                )
            except Exception:
                pass

        return response

    def summary(self) -> Dict:
        avg = (self._total_duration_ms // self._total) if self._total else 0
        return {
            "total_processed": self._total,
            "total_duration_ms": self._total_duration_ms,
            "avg_duration_ms": avg,
            "by_classification": dict(self._by_class),
        }


class _ContextProxy:
    """Minimal proxy that exposes context summary data to the citation parser.

    The full ContextPackage isn't re-fetched for citations — we use the
    summary dict recorded in ConnectorResult.context_summary.
    """
    def __init__(self, summary: dict) -> None:
        # The summary is ContextMetadata.to_dict() — it doesn't have full content,
        # so knowledge/memory/policy lists will be empty. That's intentional:
        # citations are best-effort. Full citation support requires passing the
        # ContextPackage through the result chain (future sprint).
        self.knowledge: list = summary.get("knowledge", [])
        self.memory: list = summary.get("memory", [])
        self.policies: list = summary.get("policies", [])
