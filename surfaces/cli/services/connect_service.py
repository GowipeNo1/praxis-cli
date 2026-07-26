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
    style: str = "http",
) -> Dict:
    """The MCP server entry to write.

    Default: local stdio serving (`praxis mcp`). With `remote` set, an HTTP entry
    pointing at the serving gateway (ADR-0006) — the tool serves fileless from the
    cloud, materializing no local brain dir.

    `style="bridge"` (Claude Desktop): its config accepts only stdio `command`
    entries, not http ones, so proxy the gateway through `mcp-remote` — a local
    stdio↔http bridge that forwards the auth header. Re-running `connect` rewrites
    this entry, so it also refreshes an expired token from the current session.
    """
    if not remote:
        return {"command": "praxis", "args": ["mcp"]}
    url = remote.rstrip("/") + "/mcp"
    if workspace_id:
        url += f"?workspace_id={workspace_id}"
    if style == "bridge":
        import sys
        args = ["-y", "mcp-remote", url]
        if token:
            args += ["--header", f"Authorization: Bearer {token}"]
        # npx is a .cmd on Windows and must be spawned via cmd; elsewhere run it directly.
        if sys.platform == "win32":
            return {"command": "cmd", "args": ["/c", "npx", *args]}
        return {"command": "npx", "args": args}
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
        """Supported tools, all writing the same `praxis mcp` stdio entry.

        Claude Code / Claude Desktop / Cursor / Antigravity use JSON `mcpServers`;
        Codex uses a TOML `[mcp_servers.<key>]` table (fmt="toml"). Antigravity's
        config path is version-split (current 2.x uses ~/.gemini/config/…; the
        manual-config doc covers the legacy path).
        """
        home = self._home
        claude_config = home / ".claude.json"
        gemini_dir = home / ".gemini"
        cursor_config = home / ".cursor" / "mcp.json"
        codex_config = home / ".codex" / "config.toml"
        desktop_config = self._claude_desktop_config()
        return [
            ConnectorTarget(
                id="claude", display_name="Claude Code",
                config_path=claude_config,
                detect_paths=[claude_config, home / ".claude"],
            ),
            ConnectorTarget(
                id="claude-desktop", display_name="Claude Desktop",
                config_path=desktop_config,
                detect_paths=[desktop_config.parent],
                remote_style="bridge",  # Desktop's config takes only stdio commands, not http entries
            ),
            ConnectorTarget(
                id="cursor", display_name="Cursor",
                config_path=cursor_config,
                detect_paths=[home / ".cursor"],
            ),
            ConnectorTarget(
                id="codex", display_name="Codex",
                config_path=codex_config,
                detect_paths=[home / ".codex"],
                fmt="toml",
            ),
            ConnectorTarget(
                id="antigravity", display_name="Antigravity",
                config_path=gemini_dir / "config" / "mcp_config.json",
                detect_paths=[gemini_dir],
            ),
        ]

    def _claude_desktop_config(self) -> Path:
        """Claude Desktop's MCP config, per-OS. Derived from _home so tests that
        inject a fake home still resolve deterministically (on Windows the
        default APPDATA is exactly ~/AppData/Roaming)."""
        import sys
        if sys.platform == "win32":
            base = self._home / "AppData" / "Roaming"
        elif sys.platform == "darwin":
            base = self._home / "Library" / "Application Support"
        else:
            base = self._home / ".config"
        return base / "Claude" / "claude_desktop_config.json"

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

        if target.fmt == "toml":
            return self._connect_toml(target, remote)

        data = self._read_config(target.config_path)
        servers = data.setdefault("mcpServers", {})
        desired = _mcp_entry(remote, token=token, workspace_id=workspace_id, style=target.remote_style)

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
        if target.fmt == "toml":
            return self._remove_toml(target)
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

    # ── Codex TOML (text-block upsert; never re-serialize a user's TOML) ──────

    # Codex reads a stdio server as a [mcp_servers.<key>] table. We edit the
    # file as text — removing/replacing only our own block — so the user's other
    # settings and comments survive untouched (there is no stdlib TOML writer).
    _CODEX_BLOCK = (
        f"[mcp_servers.{MCP_SERVER_KEY}]\n"
        'command = "praxis"\n'
        'args = ["mcp"]\n'
    )

    def _connect_toml(self, target: ConnectorTarget, remote: Optional[str]) -> ConnectResult:
        if remote:
            raise ConnectError(
                "Codex serves local stdio only — it cannot use the remote gateway. "
                "Connect it locally: `praxis connect codex --remote ''` (or after `praxis logout`)."
            )
        text = target.config_path.read_text(encoding="utf-8") if target.config_path.exists() else ""
        desired = _toml_upsert_block(text, MCP_SERVER_KEY, self._CODEX_BLOCK)
        if desired == text:
            return ConnectResult(
                target_id=target.id, display_name=target.display_name,
                action="unchanged", config_path=str(target.config_path),
                detail="Already configured",
            )
        self._write_text(target.config_path, desired)
        return ConnectResult(
            target_id=target.id, display_name=target.display_name,
            action="configured", config_path=str(target.config_path),
            detail=f"MCP server '{MCP_SERVER_KEY}' added",
        )

    def _remove_toml(self, target: ConnectorTarget) -> ConnectResult:
        text = target.config_path.read_text(encoding="utf-8") if target.config_path.exists() else ""
        stripped, removed = _toml_remove_block(text, MCP_SERVER_KEY)
        if not removed:
            return ConnectResult(
                target_id=target.id, display_name=target.display_name,
                action="unchanged", config_path=str(target.config_path),
                detail="Not configured",
            )
        self._write_text(target.config_path, stripped)
        return ConnectResult(
            target_id=target.id, display_name=target.display_name,
            action="removed", config_path=str(target.config_path),
            detail=f"MCP server '{MCP_SERVER_KEY}' removed",
        )

    @staticmethod
    def _write_text(path: Path, text: str) -> None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        except OSError as exc:
            raise ConnectError(f"Could not write {path}: {exc}")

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


def _toml_remove_block(text: str, key: str) -> tuple[str, bool]:
    """Drop the `[mcp_servers.<key>]` table (header to next top-level `[` or EOF),
    leaving all other lines — and any comments — exactly as they were."""
    header = f"[mcp_servers.{key}]"
    lines = text.splitlines()
    out: List[str] = []
    removed = False
    i = 0
    while i < len(lines):
        if lines[i].strip() == header:
            removed = True
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith("["):
                i += 1
        else:
            out.append(lines[i])
            i += 1
    return "\n".join(out), removed


def _toml_upsert_block(text: str, key: str, block: str) -> str:
    """Return `text` with our block appended (existing one replaced). Idempotent:
    once written in this normalized form, re-running yields byte-identical text."""
    without, _ = _toml_remove_block(text, key)
    head = without.rstrip()
    return (head + "\n\n" if head else "") + block.rstrip() + "\n"
