"""ConnectService — detects AI tools and writes the Praxis MCP server entry.

Rules (per ADR-050):
  - stdio MCP entry: {"command": "praxis", "args": ["mcp"]}
  - read-merge-write: NEVER clobber other mcpServers entries
  - idempotent: re-running updates only the praxis entry
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from surfaces.cli.contracts.connect_contract import (
    MCP_SERVER_KEY,
    ConnectorTarget,
    ConnectResult,
)
from surfaces.cli.core.errors import ConnectError


def _mcp_entry(
    remote: Optional[str] = None,
    *,
    token: Optional[str] = None,
    workspace_id: Optional[str] = None,
) -> Dict:
    """The MCP server entry to write.

    Default: local stdio serving (`praxis mcp`). With `remote` set, an HTTP entry
    pointing at the serving gateway (ADR-0006) — the tool serves fileless from the
    cloud, materializing no local brain dir.
    """
    if not remote:
        return {"command": "praxis", "args": ["mcp"]}
    url = remote.rstrip("/") + "/mcp"
    if workspace_id:
        url += f"?workspace_id={workspace_id}"
    entry: Dict = {"type": "http", "url": url}
    if token:
        entry["headers"] = {"Authorization": f"Bearer {token}"}
    return entry


class ConnectService:
    """Manages MCP config entries for supported AI tools."""

    def __init__(self, home: Optional[Path] = None):
        self._home = home or Path.home()

    # ── Targets ───────────────────────────────────────────────────────────────

    def targets(self) -> List[ConnectorTarget]:
        """Supported tools: Claude Code + Antigravity (both stdio MCP, same entry).

        Antigravity's config path is version-split (current 2.x uses
        ~/.gemini/config/mcp_config.json; launch-era builds used
        ~/.gemini/antigravity/mcp_config.json). We write the current path; the
        manual-config doc (docs/antigravity-mcp.md) covers the legacy path and
        the IDE's "View raw config" button for confirmation.
        """
        claude_config = self._home / ".claude.json"
        gemini_dir = self._home / ".gemini"
        return [
            ConnectorTarget(
                id="claude",
                display_name="Claude Code",
                config_path=claude_config,
                detect_paths=[claude_config, self._home / ".claude"],
            ),
            ConnectorTarget(
                id="antigravity",
                display_name="Antigravity",
                config_path=gemini_dir / "config" / "mcp_config.json",
                detect_paths=[gemini_dir],
            ),
        ]

    def get_target(self, target_id: str) -> ConnectorTarget:
        for t in self.targets():
            if t.id == target_id:
                return t
        supported = ", ".join(t.id for t in self.targets())
        raise ConnectError(
            f"Unknown tool '{target_id}'. Supported: {supported}"
        )

    # ── Operations ────────────────────────────────────────────────────────────

    def connect(
        self,
        target_id: str,
        *,
        remote: Optional[str] = None,
        token: Optional[str] = None,
        workspace_id: Optional[str] = None,
    ) -> ConnectResult:
        """Write the Praxis MCP entry into the tool's config (merge, idempotent).

        `remote` (a gateway base URL) writes an HTTP entry that serves fileless
        from the cloud (ADR-0006); omit it for the default local stdio entry.
        """
        target = self.get_target(target_id)
        if not target.is_detected:
            return ConnectResult(
                target_id=target.id,
                display_name=target.display_name,
                action="skipped",
                config_path=str(target.config_path),
                detail=f"{target.display_name} not detected on this machine",
            )

        data = self._read_config(target.config_path)
        servers = data.setdefault("mcpServers", {})
        desired = _mcp_entry(remote, token=token, workspace_id=workspace_id)

        if servers.get(MCP_SERVER_KEY) == desired:
            return ConnectResult(
                target_id=target.id,
                display_name=target.display_name,
                action="unchanged",
                config_path=str(target.config_path),
                detail="Already configured",
            )

        servers[MCP_SERVER_KEY] = desired
        self._write_config(target.config_path, data)
        return ConnectResult(
            target_id=target.id,
            display_name=target.display_name,
            action="configured",
            config_path=str(target.config_path),
            detail=f"MCP server '{MCP_SERVER_KEY}' added",
        )

    def remove(self, target_id: str) -> ConnectResult:
        """Remove the Praxis MCP entry, leaving everything else untouched."""
        target = self.get_target(target_id)
        data = self._read_config(target.config_path)
        servers = data.get("mcpServers", {})

        if MCP_SERVER_KEY not in servers:
            return ConnectResult(
                target_id=target.id,
                display_name=target.display_name,
                action="unchanged",
                config_path=str(target.config_path),
                detail="Not configured",
            )

        del servers[MCP_SERVER_KEY]
        self._write_config(target.config_path, data)
        return ConnectResult(
            target_id=target.id,
            display_name=target.display_name,
            action="removed",
            config_path=str(target.config_path),
            detail=f"MCP server '{MCP_SERVER_KEY}' removed",
        )

    def status(self) -> List[Dict]:
        """Detection + configuration status for every supported tool."""
        return [
            {
                "id": t.id,
                "display_name": t.display_name,
                "detected": t.is_detected,
                "configured": t.is_configured,
                "config_path": str(t.config_path),
            }
            for t in self.targets()
        ]

    # ── Config IO ─────────────────────────────────────────────────────────────

    @staticmethod
    def _read_config(path: Path) -> Dict:
        if not path.exists():
            return {}
        try:
            content = path.read_text(encoding="utf-8")
            return json.loads(content) if content.strip() else {}
        except json.JSONDecodeError as exc:
            raise ConnectError(
                f"Could not parse {path} — fix or back up the file first: {exc}"
            )
        except OSError as exc:
            raise ConnectError(f"Could not read {path}: {exc}")

    @staticmethod
    def _write_config(path: Path, data: Dict) -> None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            raise ConnectError(f"Could not write {path}: {exc}")
