"""ResponseRuntime — public OS API for the full question-to-normalized-response pipeline."""
from __future__ import annotations
from typing import Any, Dict, Optional

from surfaces.cli.runtime.response.contracts.ai_response import AIResponse
from surfaces.cli.runtime.response.contracts.response_query import ResponseQuery


class ResponseRuntime:
    """Stable public interface for the complete OS execution pipeline.

    Pipeline:
        ResponseRuntime.process(query)
            → ConnectorRuntime.query()         [context + model dispatch]
            → ResponseValidator.validate()     [error detection]
            → ResponseParser.*                 [extraction]
            → ConfidenceScorer.score()         [heuristic confidence]
            → ResponseClassifier.classify()    [INFORMATIONAL|ACTIONABLE|AMBIGUOUS|ERROR]
            → ResponseRouter.route()           [OS action routing]
            → AIResponse                       [normalized OS contract]
    """

    def __init__(self, service: Any) -> None:
        self._service = service
        self._last_response: Optional[AIResponse] = None

    def process(self, query: ResponseQuery) -> AIResponse:
        """Run a question through the full pipeline and return a normalized AIResponse."""
        response = self._service.process(query)
        self._last_response = response
        return response

    def summary(self) -> Dict:
        """Return aggregate processing statistics."""
        return self._service.summary()

    def explain(self) -> Dict:
        """Return metadata for the last processed response."""
        if self._last_response is None:
            return {}
        return self._last_response.to_dict()
