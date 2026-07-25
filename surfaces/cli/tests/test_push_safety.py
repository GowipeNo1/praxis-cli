"""S-R9 gate evals — `push` must not destroy the only copy (docs/SPRINTS.md S-R9).

ADR-0006 §6 permits deleting the local brain only "after a **confirmed** push".
Today "confirmed" means only that a POST returned JSON: `push()` rmtree's the
brain dir the moment the gateway hands back any `brain_hash`, without comparing
it to the local manifest and without reading the artifact back. The transient-
local model stays (founder: "there should be no local brain") — what changes is
that deletion is gated on a real round-trip proof.

  1. wrong hash returned      -> local brain intact, loud failure
  2. short/truncated hash     -> local brain intact, loud failure
  3. read-back unavailable    -> local brain intact (gateway 500 on /pull)
  4. read-back tampered       -> local brain intact (ADR-0003 seal fails on the way back)
  5. verified round-trip      -> artifact byte-identical under verify=True, THEN deleted
  6. CLI surfaces the miss    -> exit != 0, brain dir still on disk, message says so
  7. token never printed      -> not in stdout/stderr/logs even when the gateway echoes it
"""
from __future__ import annotations

import io
import json
import logging
import tarfile
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from typer.testing import CliRunner

from surfaces.cli.app import app, container
from surfaces.cli.core.errors import BrainError
from surfaces.cli.services import cloud_client
from surfaces.cli.runtime.brain.artifact import load_artifact, write_artifact, MANIFEST_FILE
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract

runner = CliRunner()

WS = "ws-partner"
TOKEN = "sess.alice.super-secret-bearer"
SKILL = "team-rule.md"
SKILL_BODY = "# Rule\n\n- Branch before committing. [evidence](https://x.example/CONTRIBUTING.md#L1)\n"


def _tiny_brain(brain_dir):
    ent = EntityContract(
        id="e1", name="commit-workflow", kind="Process", repository="partner/repo",
        document="CONTRIBUTING.md", chunk="c1", evidence_id="ev1", metadata={},
    )
    claim = ClaimContract(
        id="cl1", subject="developer", predicate="requires", object="branch before committing",
        confidence=1.0, evidence="ev1",
        metadata={"human_readable": "developer requires branch before committing"},
    )
    return write_artifact(
        brain_dir, workspace_id=WS, workspace_name="partner", repositories=[],
        entities=[ent], claims=[claim], relationships=[], skills={SKILL: SKILL_BODY},
    )


def _tamper(tar_bytes: bytes) -> bytes:
    """Mutate a claim byte and re-pack: content changes, manifest.brain_hash does not."""
    src = tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz")
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as dst:
        for m in src.getmembers():
            data = src.extractfile(m).read()
            if m.name.endswith("claims.jsonl"):
                data = data.replace(b"branch before committing", b"tampered by an attacker!")
            info = tarfile.TarInfo(name=m.name)
            info.size = len(data)
            info.mtime = 0
            dst.addfile(info, io.BytesIO(data))
    src.close()
    return out.getvalue()


# ── adversarial gateway double ───────────────────────────────────────────────────
# Content-addressed like the real one, but each behaviour the gate names can be
# switched on: hand back a wrong hash, a truncated hash, refuse the read-back,
# corrupt the stored blob, or echo the caller's bearer token in an error body.

class _Ctl:
    hash_override = None      # str -> return this from /push instead of the real hash
    fail_pull = False         # /pull -> 500
    corrupt_stored = False    # store a tampered blob so the read-back fails the seal
    echo_token = False        # /push -> 400 whose body contains the Authorization header


class _Gateway(BaseHTTPRequestHandler):
    blobs: dict = {}

    def log_message(self, *a):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0)
        if _Ctl.echo_token:
            return self._json(400, {"error": f"rejected request with {self.headers.get('Authorization')}"})
        tar = tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz")
        manifest = json.loads(tar.extractfile(MANIFEST_FILE).read().decode("utf-8"))
        real_hash = manifest["brainHash"]
        type(self).blobs[real_hash] = _tamper(raw) if _Ctl.corrupt_stored else raw
        type(self).blobs["__ref__"] = real_hash
        self._json(200, {"brain_hash": _Ctl.hash_override or real_hash})

    def do_GET(self):
        if _Ctl.fail_pull:
            return self._json(500, {"error": "blob store unavailable"})
        blob = type(self).blobs.get(type(self).blobs.get("__ref__", ""), b"")
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def _json(self, status, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@contextmanager
def _gateway(**flags):
    for k, v in flags.items():
        setattr(_Ctl, k, v)
    _Gateway.blobs = {}
    httpd = HTTPServer(("127.0.0.1", 0), _Gateway)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        t.join(timeout=5)
        for k in ("hash_override", "fail_pull", "corrupt_stored", "echo_token"):
            setattr(_Ctl, k, None if k == "hash_override" else False)


# ── 1+2. a hash that is not ours must never authorise a delete ───────────────────

@pytest.mark.parametrize("bad_hash, label", [
    ("0" * 64, "wrong"),
    ("abc123", "short"),
])
def test_bad_hash_from_gateway_leaves_local_brain_intact(tmp_path, bad_hash, label):
    brain_dir = tmp_path / "brain"
    manifest = _tiny_brain(brain_dir)

    with _gateway(hash_override=bad_hash) as base_url:
        with pytest.raises(BrainError) as exc:
            cloud_client.push(brain_dir, base_url, TOKEN, workspace_id=WS)

    assert "hash" in str(exc.value).lower(), f"{label} hash must fail loudly, said: {exc.value}"
    assert (brain_dir / MANIFEST_FILE).exists(), f"{label} hash deleted the local brain"
    assert load_artifact(brain_dir, verify=True).manifest.brain_hash == manifest.brain_hash


# ── 3. the artifact must be readable back before anything is removed ─────────────

def test_unreadable_readback_leaves_local_brain_intact(tmp_path):
    brain_dir = tmp_path / "brain"
    _tiny_brain(brain_dir)

    with _gateway(fail_pull=True) as base_url:
        with pytest.raises((BrainError, cloud_client.CloudError)):
            cloud_client.push(brain_dir, base_url, TOKEN, workspace_id=WS)

    assert (brain_dir / MANIFEST_FILE).exists()
    load_artifact(brain_dir, verify=True)  # still sealed and loadable


# ── 4. a stored blob that fails the ADR-0003 seal must not authorise a delete ─────

def test_tampered_readback_leaves_local_brain_intact(tmp_path):
    brain_dir = tmp_path / "brain"
    _tiny_brain(brain_dir)

    with _gateway(corrupt_stored=True) as base_url:
        with pytest.raises(BrainError):
            cloud_client.push(brain_dir, base_url, TOKEN, workspace_id=WS)

    assert (brain_dir / MANIFEST_FILE).exists()
    load_artifact(brain_dir, verify=True)


# ── 5. the verified round-trip: byte-identical, and only then transient-local ─────

def test_verified_round_trip_is_byte_identical_then_deletes(tmp_path):
    brain_dir = tmp_path / "brain"
    manifest = _tiny_brain(brain_dir)
    before = {p.relative_to(brain_dir).as_posix(): p.read_bytes()
              for p in sorted(brain_dir.rglob("*")) if p.is_file()}

    with _gateway() as base_url:
        brain_hash = cloud_client.push(brain_dir, base_url, TOKEN, workspace_id=WS)
        assert brain_hash == manifest.brain_hash
        assert not brain_dir.exists(), "confirmed push must leave no local brain (ADR-0006 §6)"

        pulled = cloud_client.pull(WS, base_url, TOKEN, tmp_path / "pulled")

    assert pulled.manifest.brain_hash == manifest.brain_hash
    after = {p.relative_to(tmp_path / "pulled").as_posix(): p.read_bytes()
             for p in sorted((tmp_path / "pulled").rglob("*")) if p.is_file()}
    assert after == before, "pulled artifact is not byte-identical to what was pushed"


def test_keep_skips_the_readback_but_still_checks_the_hash(tmp_path):
    """--keep risks nothing, so it does not pay for a download — but a hash that
    is not ours is still an error worth surfacing."""
    brain_dir = tmp_path / "brain"
    _tiny_brain(brain_dir)

    with _gateway(hash_override="0" * 64) as base_url:
        with pytest.raises(BrainError):
            cloud_client.push(brain_dir, base_url, TOKEN, workspace_id=WS, delete_after=False)
    assert (brain_dir / MANIFEST_FILE).exists()

    with _gateway() as base_url:
        cloud_client.push(brain_dir, base_url, TOKEN, workspace_id=WS, delete_after=False)
    assert (brain_dir / MANIFEST_FILE).exists()


# ── 6. the CLI surface says what happened, and keeps the brain ───────────────────

def test_cli_push_keeps_brain_and_fails_loudly_on_mismatch(tmp_path, monkeypatch):
    brain_dir = tmp_path / "brain"
    _tiny_brain(brain_dir)
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain_dir))
    monkeypatch.setenv("PRAXIS_AUTOSYNC", "1")  # don't touch git hooks from a test

    with _gateway(hash_override="0" * 64) as base_url:
        monkeypatch.setenv("PRAXIS_CLOUD_URL", base_url)
        monkeypatch.setenv("PRAXIS_CLOUD_TOKEN", TOKEN)
        result = runner.invoke(app, ["push"])

    assert result.exit_code != 0, result.output
    assert (brain_dir / MANIFEST_FILE).exists(), "CLI push deleted the brain on a failed verify"
    assert "kept" in result.output.lower() or "nothing was removed" in result.output.lower(), result.output
    assert "local brain removed" not in result.output.lower(), result.output
    assert "pushed and sealed" not in result.output.lower(), result.output


# ── 7. the bearer token never reaches the terminal or the log ────────────────────

def test_token_never_appears_in_output_or_logs(tmp_path, monkeypatch, caplog):
    brain_dir = tmp_path / "brain"
    _tiny_brain(brain_dir)
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain_dir))
    monkeypatch.setenv("PRAXIS_AUTOSYNC", "1")

    with caplog.at_level(logging.DEBUG):
        with _gateway(echo_token=True) as base_url:  # hostile gateway echoes what we sent
            monkeypatch.setenv("PRAXIS_CLOUD_URL", base_url)
            monkeypatch.setenv("PRAXIS_CLOUD_TOKEN", TOKEN)
            result = runner.invoke(app, ["push"])

    assert result.exit_code != 0
    assert TOKEN not in result.output, "bearer token leaked into CLI output"
    assert TOKEN not in caplog.text, "bearer token leaked into the log"
    assert (brain_dir / MANIFEST_FILE).exists()
