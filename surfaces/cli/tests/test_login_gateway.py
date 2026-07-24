"""`praxis login --remote` gateway wiring (ADR-0007).

The full auth gate (session issue/verify, IDOR, revocation) lives in the praxis
repo (tests/test_gateway_auth.py) against the real gateway. Here we cover the
CLI side: the client hits /auth/github + /workspace correctly, the session is
persisted to cloud.json, and `_gateway_login` runs the device-flow -> exchange
-> provision -> persist sequence. The gateway is a stdlib stub (no praxis import).
"""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from surfaces.cli.services import cloud_client
from surfaces.cli.commands import login as login_cmd


class _StubGateway(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        route = self.path
        if route == "/auth/github":
            if body.get("github_token") != "gho_real":
                return self._json(401, {"error": "bad github token"})
            return self._json(200, {"session_token": "sess.alice.signed",
                                    "login": "alice", "github_id": "1001"})
        if route == "/workspace":
            if self.headers.get("Authorization") != "Bearer sess.alice.signed":
                return self._json(401, {"error": "unauthorized"})
            name = body.get("name")
            ws = f"alice/{name.lower()}" if name else "alice"
            return self._json(200, {"workspace_id": ws, "created": True})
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


def test_authenticate_and_provision_hit_the_gateway():
    with _stub() as base_url:
        sess = cloud_client.authenticate(base_url, "gho_real")
        assert sess["login"] == "alice" and sess["session_token"] == "sess.alice.signed"
        assert cloud_client.provision_workspace(base_url, sess["session_token"], "MyRepo") == "alice/myrepo"
        assert cloud_client.provision_workspace(base_url, sess["session_token"], None) == "alice"

        with pytest.raises(cloud_client.CloudError) as e:
            cloud_client.authenticate(base_url, "gho_wrong")
        assert e.value.status == 401


def test_cloud_config_round_trips_and_is_isolated():
    # conftest points PRAXIS_CLOUD_CONFIG at a per-test tmp file
    assert cloud_client.load_cloud_config() == {}
    cloud_client.save_cloud_config({"url": "http://gw", "token": "t", "workspace": "alice/repo"})
    assert cloud_client.load_cloud_config() == {"url": "http://gw", "token": "t", "workspace": "alice/repo"}


def test_gateway_login_persists_session(monkeypatch):
    # stub the GitHub device flow so no real network / no browser step
    from surfaces.cli.services.github_auth import GitHubDeviceFlow
    monkeypatch.setattr(GitHubDeviceFlow, "start",
                        lambda self: {"verification_uri": "https://github.com/login/device",
                                      "user_code": "ABCD-1234", "device_code": "dc", "interval": 0})
    monkeypatch.setattr(GitHubDeviceFlow, "poll", lambda self, *a, **k: "gho_real")

    with _stub() as base_url:
        login_cmd._gateway_login(base_url, "MyRepo")

    cfg = cloud_client.load_cloud_config()
    assert cfg == {"url": base_url, "token": "sess.alice.signed", "workspace": "alice/myrepo"}
