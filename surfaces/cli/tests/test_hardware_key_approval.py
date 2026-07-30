"""S-IN3a — `praxis skills approve --hardware-key` (ADR-0018).

The core crypto lives in `praxis.brain.hardware_signing` and is pinned by the
kernel's own suite. These pin the CLI half of ADR-0018's gate:

1. approving WITHOUT a hardware key is byte-for-byte today's ADR-0009 behaviour —
   no `hw_*` fields, no new failure mode (item 1, the regression);
2. approving WITH one embeds an assertion the verifier accepts, and
   `praxis skills verify` is the surface that confirms it (item 2);
3. editing a certified skill after signing makes `praxis skills verify` fail
   (item 3).

The authenticator is injected at the `signer` seam, so everything except the
literal CTAP-HID call is under test. That last inch — a finger on a real key —
is **unverified**: no physical authenticator was available when this landed, and
ADR-0018 records it as an open item rather than a passing gate.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

pytest.importorskip("fido2", reason="hardware signing needs the `hardware` extra")

from praxis.brain.hardware_signing import (
    SIGNED,
    UNSIGNED,
    register_credential,
    verify_signature,
)

from surfaces.cli.app import app, container
from surfaces.cli.commands.skills import approve_skill, hardware_registry_path
from surfaces.cli.contracts.identity_contract import UserIdentity

runner = CliRunner()

_CERTIFIABLE = (
    "---\n"
    "name: commit-style\n"
    "description: test\n"
    "---\n\n"
    "# Commit style\n\n"
    "## Requirements\n\n"
    "- Commits must use the conventional format\n"
    "  — [evidence](https://example.com/CONTRIBUTING.md#L1-L2)\n"
)


def _draft(store: Path, name: str = "commit-style.md") -> None:
    d = store / "drafts"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(_CERTIFIABLE, encoding="utf-8")


def _identity() -> UserIdentity:
    return UserIdentity(name="Ada Lovelace", email="ada@example.com", device_id="dev-1234abcd")


class _FakeKey:
    """Software stand-in for the physical authenticator, at the `signer` seam."""

    def __init__(self, credential_id: bytes = b"cred-cli-1") -> None:
        import base64

        from cryptography.hazmat.primitives.asymmetric import ec
        from fido2 import cbor
        from fido2.cose import ES256

        self._b64 = lambda b: base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")
        self.credential_id = credential_id
        self._key = ec.generate_private_key(ec.SECP256R1())
        self.public_key = cbor.encode(ES256.from_cryptography_key(self._key.public_key()))
        self.touches = 0

    def __call__(self, challenge: bytes) -> dict:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec

        self.touches += 1
        client_data = json.dumps(
            {"type": "webauthn.get", "challenge": self._b64(challenge), "origin": "praxis://local"},
            separators=(",", ":"),
        ).encode("utf-8")
        authenticator_data = hashlib.sha256(b"praxis").digest() + b"\x01" + b"\x00\x00\x00\x01"
        return {
            "credential_id": self.credential_id,
            "public_key": self.public_key,
            "client_data": client_data,
            "authenticator_data": authenticator_data,
            "signature": self._key.sign(
                authenticator_data + hashlib.sha256(client_data).digest(),
                ec.ECDSA(hashes.SHA256()),
            ),
        }


def _isolate(tmp_path, monkeypatch):
    """Scratch identity + skills store, so no test reads the developer's ~/.praxis."""
    workspace = tmp_path / ".praxis" / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(container.context, "workspace_dir", workspace)
    monkeypatch.setenv("PRAXIS_SKILLS_DIR", str(tmp_path / ".praxis" / "skills"))
    monkeypatch.chdir(tmp_path)
    return workspace


# ── gate item 1: the unsigned path is untouched ──────────────────────────────────

def test_approve_without_a_key_is_unchanged(tmp_path):
    store = tmp_path / "skills"
    _draft(store)
    md = approve_skill("commit-style", store, _identity()).read_text(encoding="utf-8")
    assert "approved_by: Ada Lovelace <ada@example.com>" in md
    assert "hw_" not in md
    assert verify_signature(md)[0] == UNSIGNED


# ── gate item 2: a signed approval, verifiable afterwards ────────────────────────

def test_approve_with_a_key_embeds_a_verifiable_signature(tmp_path):
    store = tmp_path / "skills"
    _draft(store)
    key = _FakeKey()
    md = approve_skill("commit-style", store, _identity(), signer=key).read_text(encoding="utf-8")
    assert key.touches == 1, "the human must touch the key exactly once per certification"
    assert "approved_by: Ada Lovelace <ada@example.com>" in md  # ADR-0009 fields kept
    assert verify_signature(md)[0] == SIGNED


def test_cli_verify_reports_signed_unsigned_and_tampered(tmp_path, monkeypatch):
    workspace = _isolate(tmp_path, monkeypatch)
    from surfaces.cli.services.identity_service import IdentityService

    IdentityService(workspace).create(name="Grace Hopper", email="grace@example.com")
    store = tmp_path / ".praxis" / "skills"

    _draft(store, "unsigned-one.md")
    assert runner.invoke(app, ["skills", "approve", "unsigned-one"]).exit_code == 0

    _draft(store, "signed-one.md")
    key = _FakeKey()
    register_credential(
        hardware_registry_path(),
        credential_id=key.credential_id,
        public_key=key.public_key,
        label="test key",
    )
    approve_skill("signed-one", store, IdentityService(workspace).load(), signer=key)

    ok = runner.invoke(app, ["skills", "verify"])
    assert ok.exit_code == 0, ok.output
    assert "signed-one" in ok.output and "unsigned-one" in ok.output

    certified = store / "certified" / "signed-one.md"
    certified.write_text(
        certified.read_text(encoding="utf-8").replace("Grace Hopper", "Mallory"), encoding="utf-8"
    )
    bad = runner.invoke(app, ["skills", "verify"])
    assert bad.exit_code != 0, bad.output


def test_cli_approve_with_hardware_key_and_no_key_present_fails_loudly(tmp_path, monkeypatch):
    workspace = _isolate(tmp_path, monkeypatch)
    from surfaces.cli.services.identity_service import IdentityService

    IdentityService(workspace).create(name="Grace Hopper", email="grace@example.com")
    _draft(tmp_path / ".praxis" / "skills")

    result = runner.invoke(app, ["skills", "approve", "commit-style", "--hardware-key"])
    assert result.exit_code != 0, result.output
    # nothing was certified, and the draft is still there to retry
    assert not list((tmp_path / ".praxis" / "skills" / "certified").glob("*.md"))
    assert (tmp_path / ".praxis" / "skills" / "drafts" / "commit-style.md").exists()


def test_unregistered_key_is_refused_before_the_draft_is_consumed(tmp_path, monkeypatch):
    """A signature from a key this workspace never registered must not certify —
    and must leave the draft intact (fail-closed, ADR-0018 §3 policy)."""
    _isolate(tmp_path, monkeypatch)
    store = tmp_path / ".praxis" / "skills"
    _draft(store)
    register_credential(
        hardware_registry_path(),
        credential_id=b"some-other-key",
        public_key=_FakeKey().public_key,
        label="the only registered key",
    )
    with pytest.raises(ValueError, match="not registered"):
        approve_skill("commit-style", store, _identity(), signer=_FakeKey())
    assert not list((store / "certified").glob("*.md"))
    assert (store / "drafts" / "commit-style.md").exists()
