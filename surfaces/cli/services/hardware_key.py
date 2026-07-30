"""The FIDO2 authenticator seam (ADR-0018, S-IN3a).

Everything in praxis that *reasons* about a hardware signature is pure and
tested: `praxis.brain.hardware_signing` verifies, `skills.approve_skill` stamps.
This module is the one place that talks to a physical key, and it is deliberately
thin — a `register()` that makes a credential and a `signer()` that produces an
assertion. Nothing else lives here, because nothing else can be exercised without
a finger on a YubiKey.

`fido2` (BSD-2-Clause, Yubico) does the CTAP2 work; we invent no crypto.

The relying-party id is `praxis.local` and the origin `https://praxis.local`:
certification is a local governance act (ADR-0005/0006), not a web login, so
there is no server to bind to. That is a naming convention, not a security
claim — what makes the assertion meaningful is that the challenge is a digest of
the certified bytes.
"""
from __future__ import annotations

from typing import Callable, Dict, List, Tuple

RP_ID = "praxis.local"
ORIGIN = f"https://{RP_ID}"
USER_NAME = "praxis-certifier"


class NoAuthenticatorError(RuntimeError):
    """No FIDO2 key is plugged in, or `fido2` is not installed."""


def _client():
    """A `Fido2Client` over the first CTAP-HID device present."""
    try:
        from fido2.client import Fido2Client
        from fido2.hid import CtapHidDevice
    except ImportError as exc:
        raise NoAuthenticatorError(
            "hardware-key signing needs the `fido2` package: pip install fido2"
        ) from exc
    device = next(CtapHidDevice.list_devices(), None)
    if device is None:
        raise NoAuthenticatorError(
            "no FIDO2 authenticator found — plug in your security key and retry, "
            "or approve without --hardware-key (ADR-0009 local-profile attribution)"
        )
    return Fido2Client(device, ORIGIN)


def register(label: str, display_name: str) -> Tuple[bytes, bytes]:
    """Make a credential on the key. Returns `(credential_id, cose_public_key)`.

    One touch. The challenge is unused afterwards — registration establishes
    *which key*; the certified bytes are what later assertions commit to.
    """
    import os

    from fido2 import cbor
    from fido2.webauthn import (
        PublicKeyCredentialCreationOptions,
        PublicKeyCredentialParameters,
        PublicKeyCredentialRpEntity,
        PublicKeyCredentialUserEntity,
    )

    result = _client().make_credential(
        PublicKeyCredentialCreationOptions(
            rp=PublicKeyCredentialRpEntity(id=RP_ID, name="Praxis certification"),
            user=PublicKeyCredentialUserEntity(
                id=label.encode("utf-8"), name=USER_NAME, display_name=display_name
            ),
            challenge=os.urandom(32),
            pub_key_cred_params=[PublicKeyCredentialParameters(type="public-key", alg=-7)],
        )
    )
    data = result.attestation_object.auth_data.credential_data
    return bytes(data.credential_id), cbor.encode(data.public_key)


def signer(credentials: List[Dict[str, object]]) -> Callable[[bytes], dict]:
    """A `challenge -> assertion` callable for `approve_skill(signer=…)`.

    `credentials` is the registry's allow-list (`[{credential_id, public_key}]`).
    The key decides which of them it holds; we pass the public key of whichever
    one answered, so the stamped file is self-verifying.
    """
    from fido2.webauthn import PublicKeyCredentialDescriptor, PublicKeyCredentialRequestOptions

    by_id = {bytes(c["credential_id"]): bytes(c["public_key"]) for c in credentials}
    if not by_id:
        raise NoAuthenticatorError(
            "no hardware key registered for this workspace — run `praxis keys register` first"
        )

    def _sign(challenge: bytes) -> dict:
        selection = _client().get_assertion(
            PublicKeyCredentialRequestOptions(
                challenge=challenge,
                rp_id=RP_ID,
                allow_credentials=[
                    PublicKeyCredentialDescriptor(type="public-key", id=cid) for cid in by_id
                ],
            )
        )
        assertion = selection.get_assertions()[0]
        credential_id = bytes(assertion.credential["id"])
        public_key = by_id.get(credential_id)
        if public_key is None:  # pragma: no cover - the key answered with an id we never allowed
            raise NoAuthenticatorError(
                "the authenticator answered with an unregistered credential — refusing to certify"
            )
        return {
            "credential_id": credential_id,
            "public_key": public_key,
            "client_data": bytes(selection.client_data),
            "authenticator_data": bytes(assertion.authenticator_data),
            "signature": bytes(assertion.signature),
        }

    return _sign


def registered_credentials(registry_path) -> List[Dict[str, object]]:
    """The registry as `signer()` wants it: decoded ids and public keys."""
    import base64

    from praxis.brain.hardware_signing import load_registry

    def _b64d(text: str) -> bytes:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))

    return [
        {"credential_id": _b64d(cid), "public_key": _b64d(str(entry["publicKey"])), **entry}
        for cid, entry in load_registry(registry_path).items()
    ]


def hardware_signer(registry_path) -> Callable[[bytes], dict]:
    """`signer()` over whatever this workspace has registered."""
    return signer(registered_credentials(registry_path))
