"""Cloud transport for the praxis serving gateway (ADR-0006), stdlib-only.

Ported from praxis `src/praxis/cloud/client.py` (the praxis repo carries the 6
gate evals). The push payload is ONLY the sealed artifact (claims/graph/skills/
manifest) — never the raw repo. `push` deletes the local brain on confirmed
upload (transient-local: the brain is a reproducible derivative, never precious
state); `connect --remote` serves straight from the gateway, materializing
nothing on the employee's disk.
"""
from __future__ import annotations

import io
import json
import shutil
import tarfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, Optional

from surfaces.cli.runtime.brain.artifact import (
    load_artifact,
    _collect_hashable_files,
    MANIFEST_FILE,
)
from surfaces.cli.core.errors import BrainError


class CloudError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"{status}: {message}")
        self.status = status


# ── packaging: brain_dir -> sealed tarball (artifact files only) ─────────────────

def pack_dir(brain_dir: Path) -> bytes:
    """Tar the on-disk artifact: manifest.json + every hashable file, .git excluded.

    Byte-preserving, so `load_artifact(verify=True)` re-checks the ADR-0003 seal
    after transport. Member names are relative posix paths — no absolute/traversal.
    """
    brain_dir = Path(brain_dir)
    manifest = brain_dir / MANIFEST_FILE
    if not manifest.exists():
        raise BrainError(f"No brain artifact at {brain_dir}. Run `praxis build` first.")
    files: Dict[str, bytes] = dict(_collect_hashable_files(brain_dir))
    files[MANIFEST_FILE] = manifest.read_bytes()

    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name in sorted(files):
            info = tarfile.TarInfo(name=name)
            info.size = len(files[name])
            info.mtime = 0
            tar.addfile(info, io.BytesIO(files[name]))
    return out.getvalue()


def _unpack(tar_bytes: bytes, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tar:
        tar.extractall(dest, filter="data")  # 3.12+ safe extraction


def manifest_workspace_id(brain_dir: Path) -> str:
    data = json.loads((Path(brain_dir) / MANIFEST_FILE).read_text(encoding="utf-8"))
    return data.get("workspace", {}).get("id", "")


# ── HTTP ─────────────────────────────────────────────────────────────────────────

def _request(method: str, url: str, token: Optional[str], *,
             body: Optional[bytes] = None, content_type: Optional[str] = None) -> bytes:
    headers = {}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise CloudError(exc.code, exc.read().decode("utf-8", "replace")) from None


# ── operations ─────────────────────────────────────────────────────────────────

def push_bytes(tar_bytes: bytes, base_url: str, token: Optional[str], *, workspace_id: str) -> str:
    raw = _request("POST", f"{base_url}/push?workspace_id={workspace_id}", token,
                   body=tar_bytes, content_type="application/octet-stream")
    return json.loads(raw)["brain_hash"]


def push(brain_dir: Path, base_url: str, token: Optional[str], *,
         workspace_id: str, delete_after: bool = True) -> str:
    """Pack + upload the sealed brain. On confirmed upload, securely remove the
    local brain dir (transient-local, ADR-0006). Returns the brain_hash."""
    brain_dir = Path(brain_dir)
    brain_hash = push_bytes(pack_dir(brain_dir), base_url, token, workspace_id=workspace_id)
    if delete_after:
        shutil.rmtree(brain_dir, ignore_errors=True)
    return brain_hash


def pull(workspace_id: str, base_url: str, token: Optional[str], dest: Path):
    """Download + unpack + verify the brain (explicit opt-in; not the default path)."""
    tar_bytes = _request("GET", f"{base_url}/pull?workspace_id={workspace_id}", token)
    _unpack(tar_bytes, Path(dest))
    return load_artifact(Path(dest), verify=True)


def remote_call(base_url: str, token: Optional[str], workspace_id: str, request: Dict) -> Dict:
    """Drive the cloud gateway's MCP route — `connect --remote` serves through this."""
    raw = _request("POST", f"{base_url}/mcp?workspace_id={workspace_id}", token,
                   body=json.dumps(request).encode("utf-8"), content_type="application/json")
    return json.loads(raw)
