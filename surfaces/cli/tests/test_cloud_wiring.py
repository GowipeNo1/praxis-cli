"""praxis push/pull/connect --remote wiring (ADR-0006 cloud serving).

Covers the port-specific transport (pack_dir round-trips through praxis-cli's own
artifact helpers, payload is artifact-only) and the new connect --remote entry.
The full HTTP round-trip + 6 fail-closed gates live in the praxis repo
(tests/test_cloud_gateway.py) against the real gateway.
"""
from __future__ import annotations

import io
import json
import tarfile

import pytest

from surfaces.cli.core.errors import BrainError
from surfaces.cli.contracts.connect_contract import MCP_SERVER_KEY
from surfaces.cli.services.connect_service import ConnectService
from surfaces.cli.services import cloud_client
from surfaces.cli.runtime.brain.artifact import load_artifact, write_artifact, MANIFEST_FILE
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract

SKILL = "team-rule.md"
SKILL_BODY = "# Rule\n\n- Branch before committing. [evidence](https://x.example/CONTRIBUTING.md#L1)\n"


def _tiny_brain(brain_dir):
    ent = EntityContract(
        id="e1", name="commit-workflow", kind="Process", repository="partner/repo",
        document="CONTRIBUTING.md", chunk="c1", evidence_id="ev1", metadata={},
    )
    claim = ClaimContract(
        id="cl1", subject="developer", predicate="requires", object="branch before committing",
        confidence=1.0, evidence="ev1", metadata={"human_readable": "developer requires branch before committing"},
    )
    return write_artifact(
        brain_dir, workspace_id="ws-partner", workspace_name="partner", repositories=[],
        entities=[ent], claims=[claim], relationships=[], skills={SKILL: SKILL_BODY},
    )


def _make_claude_home(tmp_path, config=None):
    (tmp_path / ".claude").mkdir()
    if config is not None:
        (tmp_path / ".claude.json").write_text(json.dumps(config), encoding="utf-8")
    return tmp_path


# ── transport port: pack_dir uses praxis-cli's own artifact helpers ─────────────

def test_pack_dir_round_trips_and_is_artifact_only(tmp_path):
    manifest = _tiny_brain(tmp_path / "brain")
    (tmp_path / "brain" / ".git").mkdir()
    (tmp_path / "brain" / ".git" / "config").write_text("secret\n", encoding="utf-8")

    tar_bytes = cloud_client.pack_dir(tmp_path / "brain")

    names = tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz").getnames()
    assert MANIFEST_FILE in names and f"skills/{SKILL}" in names
    for n in names:
        assert not n.startswith("/") and ".." not in n and not n.startswith(".git"), n

    if not hasattr(tarfile, "data_filter"):
        pytest.skip("no tarfile safe-extraction filter on this Python patch release")
    cloud_client._unpack(tar_bytes, tmp_path / "pulled")
    brain = load_artifact(tmp_path / "pulled", verify=True)  # seal re-checked after transport
    assert brain.manifest.brain_hash == manifest.brain_hash
    assert cloud_client.manifest_workspace_id(tmp_path / "pulled") == "ws-partner"


def test_unpack_fails_closed_without_safe_extraction_filter(tmp_path, monkeypatch):
    """Pre-3.10.12 / pre-3.11.4 patch releases lack tarfile's "data" filter.

    requires-python allows them, so _unpack must refuse rather than extract a
    server-supplied archive with the path-traversal guard silently dropped.
    """
    _tiny_brain(tmp_path / "brain")
    tar_bytes = cloud_client.pack_dir(tmp_path / "brain")
    monkeypatch.delattr(tarfile, "data_filter", raising=False)

    with pytest.raises(BrainError, match="safe-extraction filter"):
        cloud_client._unpack(tar_bytes, tmp_path / "pulled")
    assert not (tmp_path / "pulled").exists()


# ── connect --remote writes a fileless HTTP entry ───────────────────────────────

def test_connect_remote_writes_http_entry(tmp_path):
    svc = ConnectService(home=_make_claude_home(tmp_path))
    result = svc.connect("claude", remote="https://brain.example.com/", token="tok", workspace_id="ws-partner")
    assert result.action == "configured"
    entry = json.loads((tmp_path / ".claude.json").read_text(encoding="utf-8"))["mcpServers"][MCP_SERVER_KEY]
    assert entry == {
        "type": "http",
        "url": "https://brain.example.com/mcp?workspace_id=ws-partner",
        "headers": {"Authorization": "Bearer tok"},
    }


def test_connect_remote_preserves_others_and_default_stays_stdio(tmp_path):
    existing = {"mcpServers": {"other": {"command": "foo"}}, "theme": "dark"}
    svc = ConnectService(home=_make_claude_home(tmp_path, existing))
    svc.connect("claude", remote="https://brain.example.com", token="tok", workspace_id="ws")
    data = json.loads((tmp_path / ".claude.json").read_text(encoding="utf-8"))
    assert data["mcpServers"]["other"] == {"command": "foo"} and data["theme"] == "dark"

    # default (no remote) still writes the local stdio entry — backward compatible
    svc.connect("claude")
    entry = json.loads((tmp_path / ".claude.json").read_text(encoding="utf-8"))["mcpServers"][MCP_SERVER_KEY]
    assert entry == {"command": "praxis", "args": ["mcp"]}
