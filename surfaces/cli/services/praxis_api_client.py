"""PraxisAPIClient — the CLI-side client for the Praxis backend API.

The CLI never holds GitHub secrets. All brain-hosting operations
(push, status) are delegated to the Praxis backend via this client.
The backend holds the GitHub App private key and mediates all writes
into the praxis-ai GitHub organization (ADR-054).

Endpoints implemented:
  POST /v1/brain/push    — upload a brain artifact, backend does the git push
  GET  /v1/brain/status  — check brain repo reachability via backend
  POST /v1/auth/verify   — validate a session token is still active

All requests carry:
  Authorization: Bearer <session_token>
  Content-Type: application/json (or multipart/form-data for push)
"""
from __future__ import annotations

import io
import json
import tarfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

from surfaces.cli.contracts.session_contract import PraxisSession
from surfaces.cli.core.errors import BrainError


class PraxisAPIClient:
    """HTTP client for the Praxis backend API."""

    DEFAULT_TIMEOUT = 30

    def __init__(self, data_dir: Path):
        self._data_dir = Path(data_dir)

    def _session(self) -> PraxisSession:
        session = PraxisSession.load(self._data_dir)
        if not session:
            raise BrainError(
                "Not logged in to Praxis. Run `praxis login` first."
            )
        return session

    def _request(
        self,
        method: str,
        path: str,
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        api_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute an authenticated API request and return parsed JSON."""
        session = self._session()
        base = (api_url or session.api_url).rstrip("/")
        url = f"{base}{path}"

        req_headers = {
            "Authorization": f"Bearer {session.session_token}",
            "Accept": "application/json",
            "User-Agent": "Praxis-CLI/1.0",
        }
        if headers:
            req_headers.update(headers)
        if data and "Content-Type" not in req_headers:
            req_headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.DEFAULT_TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
                detail = json.loads(body).get("detail", body)
            except Exception:
                detail = body or str(exc)
            raise BrainError(f"Praxis API error {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise BrainError(
                f"Could not reach Praxis backend at {url}. "
                f"Check your network connection: {exc.reason}"
            ) from exc

    # ─── Public API ────────────────────────────────────────────────────────────

    def is_authenticated(self) -> bool:
        """Return True if a valid local session exists."""
        return PraxisSession.load(self._data_dir) is not None

    def push_brain(
        self,
        workspace_id: str,
        brain_dir: Path,
        message: str,
    ) -> Dict[str, Any]:
        """Package brain_dir as a tar.gz and upload to the Praxis API.

        The backend validates the session, mints an installation token via the
        GitHub App, and commits the artifact to praxis-ai/brain-<workspace_id>.

        Returns a dict with at least:
          { "success": bool, "repo_url": str, "commit_sha": str, "detail": str }
        """
        brain_dir = Path(brain_dir)
        if not brain_dir.exists():
            raise BrainError(
                f"No brain artifact at {brain_dir}. Run `praxis build` first."
            )

        manifest_path = brain_dir / "manifest.json"
        if not manifest_path.exists():
            raise BrainError(
                f"No manifest.json found at {manifest_path}. Run `praxis build` first."
            )
        try:
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            compact_manifest = json.dumps(manifest_data, separators=(',', ':'))
        except Exception as e:
            raise BrainError(f"Failed to parse manifest.json: {e}")

        # Package brain directory into an in-memory tarball
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            tar.add(brain_dir, arcname="brain")
        payload = buf.getvalue()

        session = self._session()
        base = session.api_url.rstrip("/")
        url = f"{base}/v1/brain/push"

        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {session.session_token}",
                "Content-Type": "application/octet-stream",
                "X-Workspace-Id": workspace_id,
                "X-Commit-Message": message,
                "X-Brain-Manifest": compact_manifest,
                "User-Agent": "Praxis-CLI/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.DEFAULT_TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
                detail = json.loads(body).get("detail", body)
            except Exception:
                detail = body or str(exc)
            raise BrainError(f"Push failed ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise BrainError(
                f"Could not reach Praxis backend: {exc.reason}"
            ) from exc

    def get_brain_status(self, workspace_id: str) -> Dict[str, Any]:
        """Query the backend for brain repo status.

        Returns a dict with at least:
          { "exists": bool, "accessible": bool, "repo_url": str, "detail": str }
        """
        return self._request(
            "GET",
            f"/v1/brain/status?workspace_id={workspace_id}",
        )

    def verify_session(self) -> Dict[str, Any]:
        """Ping the backend to verify the session is still valid."""
        return self._request("GET", "/v1/auth/verify")
