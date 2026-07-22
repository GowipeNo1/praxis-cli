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
