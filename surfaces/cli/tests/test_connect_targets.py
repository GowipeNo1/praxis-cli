"""Connectors for Cursor, Codex, and the Claude desktop app.

Each target writes the same `praxis mcp` stdio server into that tool's own MCP
config, read-merge-write so nothing else in the file is disturbed. Cursor and
Claude Desktop use JSON `mcpServers`; Codex uses a TOML `[mcp_servers.<key>]`
table (no stdlib TOML writer, so we edit the file as text and must preserve the
user's other settings + comments).
"""
import json
import sys

import pytest
import tomllib

from surfaces.cli.contracts.connect_contract import MCP_SERVER_KEY
from surfaces.cli.core.errors import ConnectError
from surfaces.cli.services.connect_service import ConnectService

STDIO = {"command": "praxis", "args": ["mcp"]}


def _svc(home):
    return ConnectService(home=home)


# ── Targets are registered ──────────────────────────────────────────────────

def test_new_targets_registered(tmp_path):
    ids = {t.id for t in _svc(tmp_path).targets()}
    assert {"cursor", "codex", "claude-desktop"} <= ids


# ── Cursor (JSON mcpServers) ────────────────────────────────────────────────

class TestCursor:
    def test_skipped_when_not_installed(self, tmp_path):
        r = _svc(tmp_path).connect("cursor")
        assert r.action == "skipped"

    def test_writes_stdio_entry(self, tmp_path):
        (tmp_path / ".cursor").mkdir()
        r = _svc(tmp_path).connect("cursor")
        assert r.action == "configured"
        cfg = json.loads((tmp_path / ".cursor" / "mcp.json").read_text())
        assert cfg["mcpServers"][MCP_SERVER_KEY] == STDIO

    def test_preserves_other_servers_and_is_idempotent(self, tmp_path):
        cur = tmp_path / ".cursor"
        cur.mkdir()
        (cur / "mcp.json").write_text(
            json.dumps({"mcpServers": {"other": {"command": "x"}}}), encoding="utf-8")
        _svc(tmp_path).connect("cursor")
        again = _svc(tmp_path).connect("cursor")
        assert again.action == "unchanged"
        cfg = json.loads((cur / "mcp.json").read_text())
        assert cfg["mcpServers"]["other"] == {"command": "x"}
        assert MCP_SERVER_KEY in cfg["mcpServers"]

    def test_remove_leaves_others(self, tmp_path):
        cur = tmp_path / ".cursor"
        cur.mkdir()
        svc = _svc(tmp_path)
        (cur / "mcp.json").write_text(
            json.dumps({"mcpServers": {"other": {"command": "x"}}}), encoding="utf-8")
        svc.connect("cursor")
        r = svc.remove("cursor")
        assert r.action == "removed"
        cfg = json.loads((cur / "mcp.json").read_text())
        assert MCP_SERVER_KEY not in cfg["mcpServers"]
        assert "other" in cfg["mcpServers"]


# ── Claude Desktop (JSON mcpServers, per-OS path) ───────────────────────────

class TestClaudeDesktop:
    def _dir(self, home):
        return _svc(home).get_target("claude-desktop").config_path.parent

    def test_skipped_when_not_installed(self, tmp_path):
        assert _svc(tmp_path).connect("claude-desktop").action == "skipped"

    def test_writes_into_platform_config(self, tmp_path):
        cfg_dir = self._dir(tmp_path)
        cfg_dir.mkdir(parents=True)
        r = _svc(tmp_path).connect("claude-desktop")
        assert r.action == "configured"
        cfg = json.loads((cfg_dir / "claude_desktop_config.json").read_text())
        assert cfg["mcpServers"][MCP_SERVER_KEY] == STDIO

    def test_path_matches_os(self, tmp_path):
        p = _svc(tmp_path).get_target("claude-desktop").config_path
        assert p.name == "claude_desktop_config.json"
        if sys.platform == "win32":
            assert "Roaming" in p.parts and "Claude" in p.parts
        elif sys.platform == "darwin":
            assert "Application Support" in str(p)
        else:
            assert ".config" in p.parts


# ── Codex (TOML mcp_servers table) ──────────────────────────────────────────

class TestCodex:
    def _codex(self, home):
        d = home / ".codex"
        d.mkdir()
        return d / "config.toml"

    def test_target_is_toml(self, tmp_path):
        assert _svc(tmp_path).get_target("codex").fmt == "toml"

    def test_skipped_when_not_installed(self, tmp_path):
        assert _svc(tmp_path).connect("codex").action == "skipped"

    def test_writes_valid_toml_table(self, tmp_path):
        self._codex(tmp_path)
        r = _svc(tmp_path).connect("codex")
        assert r.action == "configured"
        cfg = tomllib.loads((tmp_path / ".codex" / "config.toml").read_text())
        assert cfg["mcp_servers"][MCP_SERVER_KEY] == {"command": "praxis", "args": ["mcp"]}

    def test_preserves_existing_settings_and_comments(self, tmp_path):
        f = self._codex(tmp_path)
        f.write_text(
            '# my codex config\n'
            'model = "o1"\n\n'
            '[mcp_servers.other]\n'
            'command = "othertool"\n',
            encoding="utf-8",
        )
        _svc(tmp_path).connect("codex")
        text = f.read_text()
        assert "# my codex config" in text          # comment survives
        cfg = tomllib.loads(text)
        assert cfg["model"] == "o1"                  # unrelated setting survives
        assert cfg["mcp_servers"]["other"] == {"command": "othertool"}
        assert MCP_SERVER_KEY in cfg["mcp_servers"]

    def test_idempotent(self, tmp_path):
        self._codex(tmp_path)
        svc = _svc(tmp_path)
        svc.connect("codex")
        first = (tmp_path / ".codex" / "config.toml").read_text()
        again = svc.connect("codex")
        assert again.action == "unchanged"
        assert (tmp_path / ".codex" / "config.toml").read_text() == first

    def test_remove_drops_only_our_table(self, tmp_path):
        f = self._codex(tmp_path)
        f.write_text('[mcp_servers.other]\ncommand = "x"\n', encoding="utf-8")
        svc = _svc(tmp_path)
        svc.connect("codex")
        assert svc.remove("codex").action == "removed"
        cfg = tomllib.loads(f.read_text())
        assert "other" in cfg["mcp_servers"]
        assert MCP_SERVER_KEY not in cfg.get("mcp_servers", {})

    def test_remote_rejected_with_clear_message(self, tmp_path):
        self._codex(tmp_path)
        with pytest.raises(ConnectError, match="stdio"):
            _svc(tmp_path).connect("codex", remote="https://gw.example.com")
