"""ConnectorRegistry — maps connector_id → BaseConnector instance."""
from __future__ import annotations
from typing import Dict

from surfaces.cli.runtime.connector.base_connector import BaseConnector


class ConnectorRegistry:
    def __init__(self) -> None:
        self._connectors: Dict[str, BaseConnector] = {}

    def register(self, connector: BaseConnector) -> None:
        self._connectors[connector.connector_id] = connector

    def get(self, connector_id: str) -> BaseConnector:
        if connector_id not in self._connectors:
            raise KeyError(f"No connector registered for id: {connector_id!r}")
        return self._connectors[connector_id]

    def list_ids(self) -> list:
        return sorted(self._connectors.keys())

    def __contains__(self, connector_id: str) -> bool:
        return connector_id in self._connectors


def build_default_registry() -> ConnectorRegistry:
    from surfaces.cli.runtime.connector.connectors.claude import ClaudeConnector
    from surfaces.cli.runtime.connector.connectors.openai import OpenAIConnector
    from surfaces.cli.runtime.connector.connectors.gemini import GeminiConnector
    from surfaces.cli.runtime.connector.connectors.local import LocalConnector
    from surfaces.cli.runtime.connector.connectors.mcp import MCPConnector

    registry = ConnectorRegistry()
    registry.register(ClaudeConnector())
    registry.register(OpenAIConnector())
    registry.register(GeminiConnector())
    registry.register(LocalConnector())
    registry.register(MCPConnector())
    return registry
