"""Cloud service for the praxis client — credential storage plus the core transport.

The transport itself (pack/push/pull/auth/members/remote_call) lives once in
`praxis.cloud.client` and is re-bound here so commands and their tests keep a
single seam to patch. What is *defined* here is the part that is genuinely
client-side and has no place in the shared core: where this machine keeps its
gateway session (ADR-0013 §2).

`push` deletes the local brain on confirmed upload — where *confirmed* means
hash-matched and read back verified, not merely "the POST returned 200" (S-R9).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict

from praxis.cloud.client import (  # noqa: F401 — the client's cloud seam
    CloudError,
    _unpack,
    add_member,
    authenticate,
    list_members,
    manifest_brain_hash,
    manifest_workspace_id,
    pack_dir,
    provision_workspace,
    pull,
    push,
    push_bytes,
    remote_call,
    remove_member,
)

from surfaces.cli.core.paths import get_praxis_dir

# ── persisted cloud session (~/.praxis/cloud.json, 0600) ─────────────────────────
# So `push`/`pull`/`connect` work after `praxis login` without re-typing a token.
# Env (PRAXIS_CLOUD_URL / PRAXIS_CLOUD_TOKEN) still wins; this is the fallback.


def cloud_config_path() -> Path:
    override = os.environ.get("PRAXIS_CLOUD_CONFIG")
    return Path(override) if override else get_praxis_dir() / "cloud.json"


def save_cloud_config(cfg: Dict) -> None:
    path = cloud_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    try:  # bearer session token — owner-only on POSIX (no-op on Windows ACLs)
        os.chmod(path, 0o600)
    except OSError:
        pass


def load_cloud_config() -> Dict:
    path = cloud_config_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
