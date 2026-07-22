"""MCPConnector — Model Context Protocol adapter.

MCP does not call a language model directly.  It formats the context as
a structured MCP tool-call payload that an MCP server can consume.
"""
import json
from surfaces.cli.runtime.connector.base_connector import BaseConnector
from surfaces.cli.runtime.connector.formatters.local import LocalFormatter


class MCPConnector(BaseConnector):
    connector_id = "mcp"
    model = "mcp-protocol"
    formatter = LocalFormatter()   # plain text preamble; payload is JSON

    def _call_model(self, prompt: str, dry_run: bool) -> str:
        """Return an MCP-style tool-call payload (always deterministic)."""
        payload = {
            "protocol": "mcp",
            "version": "1.0",
            "tool": "query",
            "input": {
                "prompt": prompt[:500],   # truncate for readability
                "dry_run": dry_run,
            },
        }
        return json.dumps(payload, indent=2)
