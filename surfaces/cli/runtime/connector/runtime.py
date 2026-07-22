"""ConnectorRuntime — public OS API for AI connector dispatch."""
from __future__ import annotations
from typing import Any, Dict, List, Optional

from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
from surfaces.cli.runtime.connector.contracts.connector_result import ConnectorResult


class ConnectorRuntime:
    """Stable public interface for dispatching questions to AI models.

    Pipeline:
        ConnectorRuntime.query(request)
            → ContextRuntime.build(question)   [assemble context]
            → PromptFormatter.format(package)  [model-specific formatting]
            → connector._call_model(prompt)    [model dispatch]
            → ConnectorResult                  [typed response]
    """

    def __init__(self, service: Any) -> None:
        self._service = service
        self._last_result: Optional[ConnectorResult] = None

    def query(self, request: ConnectorRequest) -> ConnectorResult:
        """Dispatch a question through the full connector pipeline."""
        result = self._service.query(request)
        self._last_result = result
        return result

    def list_connectors(self) -> List[str]:
        """Return the IDs of all registered connectors."""
        return self._service.list_connectors()

    def summary(self) -> Dict:
        """Return aggregate query statistics."""
        return self._service.summary()

    def explain(self) -> Dict:
        """Return metadata for the last connector operation."""
        if self._last_result is None:
            return {}
        return self._last_result.to_dict()
