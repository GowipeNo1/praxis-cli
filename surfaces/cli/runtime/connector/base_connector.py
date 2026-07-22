"""BaseConnector — abstract base every model connector must inherit.

The shape is always:
    package  = context_runtime.build(question)
    prompt   = self.formatter.format(package)
    answer   = self._call_model(prompt, dry_run)
    result   = ConnectorResult(...)

Subclasses override only _call_model().
"""
from __future__ import annotations
import time
from abc import ABC, abstractmethod
from typing import Any

from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
from surfaces.cli.runtime.connector.contracts.connector_result import ConnectorResult
from surfaces.cli.runtime.connector.formatter import PromptFormatter


class BaseConnector(ABC):
    connector_id: str = "base"
    model: str = "base"
    formatter: PromptFormatter

    def query(self, request: ConnectorRequest, context_runtime: Any) -> ConnectorResult:
        """Assemble context, format, call model, return typed result."""
        t_start = time.perf_counter()

        # 1. Assemble context from all five runtimes
        kwargs = dict(request.context_query_kwargs)
        kwargs.setdefault("workspace", request.workspace)
        if request.repository:
            kwargs["repository"] = request.repository
        package = context_runtime.build(request.question, **kwargs)

        # 2. Format for this model family
        prompt = self.formatter.format(package)

        # 3. Call model (or return stub if dry_run)
        answer = self._call_model(prompt, request.dry_run)

        duration = int((time.perf_counter() - t_start) * 1000)

        # 4. Build context summary for the result (avoids circular package reference)
        meta = package.metadata
        context_summary = meta.to_dict() if meta else {}

        return ConnectorResult(
            answer=answer,
            connector_id=self.connector_id,
            model=self.model,
            question=request.question,
            duration_ms=duration,
            prompt_used=prompt,
            dry_run=request.dry_run,
            metadata={"formatter": self.formatter.model_id},
            context_summary=context_summary,
        )

    @abstractmethod
    def _call_model(self, prompt: str, dry_run: bool) -> str:
        """Send prompt to the model (or return stub when dry_run=True)."""
        ...
