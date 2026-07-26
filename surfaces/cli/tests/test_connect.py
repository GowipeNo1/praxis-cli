"""Tests for praxis connect — service and command."""
import json

import pytest

from surfaces.cli.contracts.connect_contract import MCP_SERVER_KEY
from surfaces.cli.core.errors import ConnectError
from surfaces.cli.services.connect_service import ConnectService


def _make_claude_home(tmp_path, config: dict | None = None):
    """Create a fake home with Claude Code installed."""
    (tmp_path / ".claude").mkdir()
    if config is not None:
        (tmp_path / ".claude.json").write_text(json.dumps(config), encoding="utf-8")
    return tmp_path


class TestDetection:
    def test_not_detected_on_empty_home(self, tmp_path):
        svc = ConnectService(home=tmp_path)
        assert svc.status()[0]["detected"] is False

    def test_detected_via_claude_dir(self, tmp_path):
        svc = ConnectService(home=_make_claude_home(tmp_path))
        assert svc.status()[0]["detected"] is True

    def test_unknown_tool_raises(self, tmp_path):
        with pytest.raises(ConnectError, match="Unknown tool"):
            ConnectService(home=tmp_path).get_target("vscode")


class TestRemoteFanout:
    """A persisted remote session makes `remote` default on. Bare `connect` then
    fans out to every tool — and Codex (stdio-only) must be skipped, not abort the
    whole batch with exit 50 (the shell bug)."""

    def test_codex_rejects_remote_at_service(self, tmp_path):
        (tmp_path / ".codex").mkdir()
        with pytest.raises(ConnectError, match="local stdio"):
            ConnectService(home=tmp_path).connect("codex", remote="https://gw.example")

    def test_bare_connect_with_remote_skips_codex_not_aborts(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        import surfaces.cli.services.connect_service as cs_mod
        from surfaces.cli.services import cloud_client
        from surfaces.cli.app import app

        (tmp_path / ".claude").mkdir()   # Claude Code detected (JSON, remote-capable)
        (tmp_path / ".codex").mkdir()    # Codex detected (TOML, stdio-only)
        real = cs_mod.ConnectService
        monkeypatch.setattr(cs_mod, "ConnectService", lambda: real(home=tmp_path))
        # An active remote session → remote defaults on for the whole batch.
        monkeypatch.setattr(cloud_client, "load_cloud_config",
                            lambda: {"url": "https://gw.example", "workspace": "ws"})

        result = CliRunner().invoke(app, ["connect"])
        assert result.exit_code == 0, result.output          # no exit-50 abort
        assert "Codex" in result.output                       # shown, skipped, not fatal
        assert "Claude Code" in result.output


class TestDesktopRemoteBridge:
    """Claude Desktop's config rejects http entries, so a remote connect must
    write an mcp-remote stdio bridge (which also refreshes the token on re-run)."""

    def _desktop_home(self, tmp_path):
        import sys
        if sys.platform == "win32":
            d = tmp_path / "AppData" / "Roaming" / "Claude"
        elif sys.platform == "darwin":
            d = tmp_path / "Library" / "Application Support" / "Claude"
        else:
            d = tmp_path / ".config" / "Claude"
        d.mkdir(parents=True)
        return tmp_path

    def test_desktop_remote_writes_bridge_not_http(self, tmp_path):
        import json
        svc = ConnectService(home=self._desktop_home(tmp_path))
        r = svc.connect("claude-desktop", remote="https://gw.example",
                        token="tok123", workspace_id="ws")
        assert r.action == "configured"
        cfg = next(p for p in tmp_path.rglob("claude_desktop_config.json"))
        entry = json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"][MCP_SERVER_KEY]
        assert "type" not in entry                       # NOT the rejected http entry
        flat = " ".join([entry["command"], *entry["args"]])
        assert "mcp-remote" in flat and "gw.example" in flat and "tok123" in flat

    def test_reconnect_refreshes_token(self, tmp_path):
        import json
        home = self._desktop_home(tmp_path)
        ConnectService(home=home).connect("claude-desktop", remote="https://gw.example", token="old")
        r = ConnectService(home=home).connect("claude-desktop", remote="https://gw.example", token="new")
        assert r.action == "configured"                  # not "unchanged" — token was refreshed
        cfg = next(p for p in tmp_path.rglob("claude_desktop_config.json"))
        flat = json.dumps(json.loads(cfg.read_text(encoding="utf-8")))
        assert "new" in flat and "old" not in flat


class TestConnect:
    def test_connect_writes_entry(self, tmp_path):
        svc = ConnectService(home=_make_claude_home(tmp_path))
        result = svc.connect("claude")
        assert result.action == "configured"
        data = json.loads((tmp_path / ".claude.json").read_text(encoding="utf-8"))
        assert data["mcpServers"][MCP_SERVER_KEY] == {"command": "praxis", "args": ["mcp"]}

    def test_connect_preserves_other_servers(self, tmp_path):
        existing = {"mcpServers": {"other-server": {"command": "foo"}}, "theme": "dark"}
        svc = ConnectService(home=_make_claude_home(tmp_path, existing))
        svc.connect("claude")
        data = json.loads((tmp_path / ".claude.json").read_text(encoding="utf-8"))
        assert data["mcpServers"]["other-server"] == {"command": "foo"}
        assert data["theme"] == "dark"
        assert MCP_SERVER_KEY in data["mcpServers"]

    def test_connect_is_idempotent(self, tmp_path):
        svc = ConnectService(home=_make_claude_home(tmp_path))
        assert svc.connect("claude").action == "configured"
        assert svc.connect("claude").action == "unchanged"

    def test_connect_skips_undetected_tool(self, tmp_path):
        svc = ConnectService(home=tmp_path)
        assert svc.connect("claude").action == "skipped"
        assert not (tmp_path / ".claude.json").exists()

    def test_connect_corrupt_config_raises(self, tmp_path):
        home = _make_claude_home(tmp_path)
        (home / ".claude.json").write_text("{not json", encoding="utf-8")
        with pytest.raises(ConnectError, match="Could not parse"):
            ConnectService(home=home).connect("claude")


class TestRemove:
    def test_remove_deletes_only_praxis_entry(self, tmp_path):
        config = {"mcpServers": {
            MCP_SERVER_KEY: {"command": "praxis", "args": ["mcp"]},
            "other-server": {"command": "foo"},
        }}
        svc = ConnectService(home=_make_claude_home(tmp_path, config))
        result = svc.remove("claude")
        assert result.action == "removed"
        data = json.loads((tmp_path / ".claude.json").read_text(encoding="utf-8"))
        assert MCP_SERVER_KEY not in data["mcpServers"]
        assert "other-server" in data["mcpServers"]

    def test_remove_when_not_configured(self, tmp_path):
        svc = ConnectService(home=_make_claude_home(tmp_path))
        assert svc.remove("claude").action == "unchanged"


class TestStatus:
    def test_configured_status(self, tmp_path):
        svc = ConnectService(home=_make_claude_home(tmp_path))
        assert svc.status()[0]["configured"] is False
        svc.connect("claude")
        assert svc.status()[0]["configured"] is True
