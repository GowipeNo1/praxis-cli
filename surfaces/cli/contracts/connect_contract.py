"""Contracts for `praxis connect` — wiring AI tools to the Company Brain MCP server.

v1 supports Claude Code only (per Sprint 48 scope). The ConnectorTarget shape
is tool-agnostic so Cursor/Codex/Gemini can be added as data, not code.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional

# The MCP server entry Praxis writes into a tool's config.
MCP_SERVER_KEY = "praxis-company-brain"


@dataclass
class ConnectorTarget:
    """A supported AI tool and where its MCP config lives."""
    id: str                      # "claude"
    display_name: str            # "Claude Code"
    config_path: Path            # e.g. ~/.claude.json
    detect_paths: List[Path]     # existence of any = tool installed
    fmt: str = "json"            # "json" (mcpServers) | "toml" (Codex mcp_servers)
    remote_style: str = "http"   # "http" (native http entry) | "bridge" (mcp-remote stdio proxy)

    @property
    def is_detected(self) -> bool:
        return any(p.exists() for p in self.detect_paths)

    @property
    def is_configured(self) -> bool:
        if not self.config_path.exists():
            return False
        try:
            text = self.config_path.read_text(encoding="utf-8")
        except OSError:
            return False
        if self.fmt == "toml":
            # Codex uses TOML: a [mcp_servers.<key>] table, not JSON mcpServers.
            # A hyphenated bare key is valid TOML, so the header is exact.
            return f"[mcp_servers.{MCP_SERVER_KEY}]" in text
        import json
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return False
        return MCP_SERVER_KEY in data.get("mcpServers", {})


@dataclass
class ConnectResult:
    """Outcome of a connect/remove operation on one target."""
    target_id: str
    display_name: str
    action: str                  # "configured" | "removed" | "unchanged" | "skipped"
    config_path: str
    detail: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
