"""`praxis members add` — read-only workspace sharing wiring (ADR-0007).

The full authz gate (owner-only add, member-can-read-not-push, non-member 403)
lives in the praxis repo (tests/test_gateway_auth.py). Here we cover the CLI side:
cloud_client.add_member hits /workspace/members correctly, and `praxis members add`
resolves the gateway URL + session token from cloud.json and calls through. The
gateway is a stdlib stub (no praxis import).
"""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from typer.testing import CliRunner

from surfaces.cli.app import app
from surfaces.cli.services import cloud_client

runner = CliRunner()


class _StubGateway(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/workspace/members":
            if self.headers.get("Authorization") != "Bearer sess.alice.signed":
                return self._json(401, {"error": "unauthorized"})
            login, gid = body.get("login"), body.get("github_id")
            if gid is None:
                gid = {"bob": "2002"}.get(login)
                if gid is None:
                    return self._json(400, {"error": "no such github user"})
            return self._json(200, {"workspace_id": body.get("workspace_id"),
                                    "github_id": str(gid), "added": True})
        self._json(404, {"error": "not found"})

    def do_GET(self):
        if self.path.startswith("/workspace/members"):
            if self.headers.get("Authorization") != "Bearer sess.alice.signed":
                return self._json(401, {"error": "unauthorized"})
            return self._json(200, {"workspace_id": "alice/repo", "owner": "1001",
                                    "members": ["2002"]})
        self._json(404, {"error": "not found"})

    def do_DELETE(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/workspace/members":
            if self.headers.get("Authorization") != "Bearer sess.alice.signed":
                return self._json(401, {"error": "unauthorized"})
            gid = body.get("github_id") or {"bob": "2002"}.get(body.get("login"))
            if gid is None:
                return self._json(400, {"error": "no such github user"})
            return self._json(200, {"workspace_id": body.get("workspace_id"),
                                    "github_id": str(gid), "removed": True})
        self._json(404, {"error": "not found"})

    def _json(self, status, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@contextmanager
def _stub():
    httpd = HTTPServer(("127.0.0.1", 0), _StubGateway)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        t.join(timeout=5)


def test_add_member_by_login_hits_the_gateway():
    with _stub() as base_url:
        out = cloud_client.add_member(base_url, "sess.alice.signed", "alice/repo", login="bob")
        assert out == {"workspace_id": "alice/repo", "github_id": "2002", "added": True}

        # a bad session token is rejected
        with pytest.raises(cloud_client.CloudError) as e:
            cloud_client.add_member(base_url, "sess.wrong", "alice/repo", login="bob")
        assert e.value.status == 401


def test_add_member_requires_login_or_id():
    with pytest.raises(ValueError):
        cloud_client.add_member("http://gw", "s", "alice/repo")


def test_members_add_command_uses_cloud_config():
    # conftest points PRAXIS_CLOUD_CONFIG at a per-test tmp file
    with _stub() as base_url:
        cloud_client.save_cloud_config({"url": base_url, "token": "sess.alice.signed",
                                        "workspace": "alice/repo"})
        result = runner.invoke(app, ["members", "add", "bob"])
        assert result.exit_code == 0, result.output
        assert "Shared alice/repo with bob" in result.output


def test_members_add_command_requires_login():
    # no cloud.json, no env -> the command refuses cleanly
    result = runner.invoke(app, ["members", "add", "bob"])
    assert result.exit_code == 1
    assert "Not logged in" in result.output


# ── S-M2: membership you can see and revoke ────────────────────────────────────

def test_members_list_command_shows_owner_and_members():
    with _stub() as base_url:
        cloud_client.save_cloud_config({"url": base_url, "token": "sess.alice.signed",
                                        "workspace": "alice/repo"})
        result = runner.invoke(app, ["members", "list"])
        assert result.exit_code == 0, result.output
        assert "alice/repo" in result.output
        assert "1001" in result.output and "2002" in result.output


def test_members_remove_command_calls_the_gateway():
    with _stub() as base_url:
        cloud_client.save_cloud_config({"url": base_url, "token": "sess.alice.signed",
                                        "workspace": "alice/repo"})
        result = runner.invoke(app, ["members", "remove", "bob"])
        assert result.exit_code == 0, result.output
        assert "Removed bob" in result.output


def test_members_list_and_remove_surface_a_gateway_refusal():
    # a non-owner session is 403'd by the real gateway; the stub 401s on a bad token
    with _stub() as base_url:
        cloud_client.save_cloud_config({"url": base_url, "token": "sess.bob.signed",
                                        "workspace": "alice/repo"})
        for argv in (["members", "list"], ["members", "remove", "bob"]):
            result = runner.invoke(app, argv)
            assert result.exit_code == 1, result.output
            assert "gateway refused" in result.output


def test_members_remove_requires_login():
    result = runner.invoke(app, ["members", "remove", "bob"])
    assert result.exit_code == 1
    assert "Not logged in" in result.output
