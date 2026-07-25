"""GitHub device-flow authentication + local credentials store.

Design (ADR: provider-wrapped identity):
  - OAuth scope is `repo` (see `_SCOPE`) — brain-repo push/pull needs write
    access, requested by default at login.
  - The access token is stored in ~/.praxis/credentials.json (0600),
    NEVER in profile.json and never logged.
  - Stdlib urllib only — no new dependencies.

Device flow: https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps#device-flow
"""
from __future__ import annotations

import datetime
import json
import os
import time
import urllib.request
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from surfaces.cli.core.errors import IdentityError

_DEVICE_CODE_URL = "https://github.com/login/device/code"
_ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"
_USER_API_URL = "https://api.github.com/user"
_SCOPE = "repo"
_CREDENTIALS_FILE = "credentials.json"

# Brain-repo push/pull needs write access, now requested by default during login.
# We retain the _BRAIN_SCOPE and key definitions for backward compatibility and
# separate flow support.
_BRAIN_SCOPE = "repo"
_BRAIN_CREDENTIALS_KEY = "github_brain"

# The official Praxis CLI OAuth App client id.
# Public — safe to commit. Device flow is designed for public clients (no secret).
# Overridable via env var for dev/testing or self-hosted forks.
_CLIENT_ID_ENV = "PRAXIS_GITHUB_CLIENT_ID"
_DEFAULT_CLIENT_ID = "Ov23lipTwiiihMdOsLC5"


def _http_post_json(url: str, data: Dict[str, str]) -> Dict[str, Any]:
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, headers={"Accept": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_get_json(url: str, token: str) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


class CredentialsStore:
    """Stores provider tokens at ~/.praxis/credentials.json with 0600 perms."""

    def __init__(self, data_dir: Path):
        self._path = Path(data_dir) / _CREDENTIALS_FILE

    def save(self, provider: str, credentials: Dict[str, Any]) -> None:
        data = self._load_all()
        data[provider] = credentials
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        try:
            os.chmod(self._path, 0o600)
        except OSError:
            pass  # Windows ACLs don't map to POSIX modes; file is still user-profile scoped

    def load(self, provider: str) -> Optional[Dict[str, Any]]:
        return self._load_all().get(provider)

    def delete(self, provider: str) -> None:
        data = self._load_all()
        if provider in data:
            del data[provider]
            self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def clear(self) -> None:
        if self._path.exists():
            self._path.unlink()

    def _load_all(self) -> Dict[str, Any]:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}


class GitHubDeviceFlow:
    """Runs the GitHub OAuth device flow for a given scope."""

    def __init__(self, client_id: Optional[str] = None, scope: str = _SCOPE):
        self._client_id = client_id or os.environ.get(_CLIENT_ID_ENV, _DEFAULT_CLIENT_ID)
        self._scope = scope

    def start(self) -> Dict[str, Any]:
        """Request a device code. Returns dict with user_code, verification_uri,
        device_code, interval, expires_in."""
        if not self._client_id:
            raise IdentityError(
                "GitHub login is not configured: no client id. "
                f"Set the {_CLIENT_ID_ENV} environment variable "
                "(or use offline login: `praxis login`)."
            )
        try:
            resp = _http_post_json(
                _DEVICE_CODE_URL, {"client_id": self._client_id, "scope": self._scope}
            )
        except Exception as exc:
            raise IdentityError(f"Could not reach GitHub to start login: {exc}")
        if "device_code" not in resp:
            raise IdentityError(f"GitHub rejected the login request: {resp}")
        return resp

    def poll(
        self,
        device_code: str,
        interval: int,
        expires_in: int,
        on_wait: Optional[Callable[[], None]] = None,
    ) -> str:
        """Poll until the user authorizes. Returns the access token."""
        deadline = time.monotonic() + expires_in
        wait = max(interval, 1)
        while time.monotonic() < deadline:
            time.sleep(wait)
            try:
                resp = _http_post_json(
                    _ACCESS_TOKEN_URL,
                    {
                        "client_id": self._client_id,
                        "device_code": device_code,
                        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    },
                )
            except Exception as exc:
                raise IdentityError(f"Could not reach GitHub while waiting: {exc}")

            error = resp.get("error")
            if not error and resp.get("access_token"):
                return resp["access_token"]
            if error == "authorization_pending":
                if on_wait:
                    on_wait()
                continue
            if error == "slow_down":
                wait += 5
                continue
            if error == "expired_token":
                raise IdentityError("The login code expired. Run `praxis login --github` again.")
            if error == "access_denied":
                raise IdentityError("Login was cancelled on GitHub.")
            raise IdentityError(f"GitHub login failed: {error or resp}")
        raise IdentityError("The login code expired. Run `praxis login --github` again.")

    def fetch_user(self, token: str) -> Dict[str, Any]:
        """Fetch the authenticated user's public profile."""
        try:
            return _http_get_json(_USER_API_URL, token)
        except Exception as exc:
            raise IdentityError(f"Could not fetch GitHub profile: {exc}")


def link_github(data_dir: Path, client_id: Optional[str] = None,
                echo: Callable[[str], None] = print) -> Dict[str, Any]:
    """Full device-flow login: returns non-secret provider metadata.

    Prints the user code + URL via `echo`, polls, stores the token in
    CredentialsStore, and returns {"username", "linked_at"} for the profile.
    """
    flow = GitHubDeviceFlow(client_id)
    info = flow.start()

    echo("")
    echo(f"  Open   : {info['verification_uri']}")
    echo(f"  Code   : {info['user_code']}")
    echo("")
    echo("  Waiting for authorization...")

    token = flow.poll(
        info["device_code"],
        int(info.get("interval", 5)),
        int(info.get("expires_in", 900)),
    )
    user = flow.fetch_user(token)
    username = user.get("login", "")

    CredentialsStore(data_dir).save(
        "github",
        {
            "access_token": token,
            "token_type": "bearer",
            "scope": _SCOPE,
            "username": username,
        },
    )
    return {
        "username": username,
        "linked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


def link_github_brain_access(data_dir: Path, client_id: Optional[str] = None,
                              echo: Callable[[str], None] = print) -> Dict[str, Any]:
    """Opt-in device-flow grant for brain-repo push/pull (scope: repo).

    Separate from `link_github` — requested only when the user first runs
    `praxis push`/`praxis pull`, stored under its own credentials key so it
    is never confused with the read:user identity token.
    """
    flow = GitHubDeviceFlow(client_id, scope=_BRAIN_SCOPE)
    info = flow.start()

    echo("")
    echo(f"  Open   : {info['verification_uri']}")
    echo(f"  Code   : {info['user_code']}")
    echo("")
    echo("  Waiting for authorization...")

    token = flow.poll(
        info["device_code"],
        int(info.get("interval", 5)),
        int(info.get("expires_in", 900)),
    )
    user = flow.fetch_user(token)
    username = user.get("login", "")

    CredentialsStore(data_dir).save(
        _BRAIN_CREDENTIALS_KEY,
        {
            "access_token": token,
            "token_type": "bearer",
            "scope": _BRAIN_SCOPE,
            "username": username,
        },
    )
    return {
        "username": username,
        "linked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


def get_brain_access_token(data_dir: Path) -> Optional[str]:
    """Return the stored repo-scoped token, or None if not yet granted."""
    import os
    is_testing = "PYTEST_CURRENT_TEST" in os.environ or os.environ.get("PRAXIS_TESTING") == "1"
    if not is_testing:
        env_token = os.environ.get("PRAXIS_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if env_token:
            return env_token

    # Load user credentials to authenticate against token-minting backend
    general_creds = CredentialsStore(data_dir).load("github")
    if not general_creds:
        return None
    user_token = general_creds.get("access_token")
    if not user_token:
        return None

    # Call Praxis token minting backend to request a GitHub App installation
    # token. Host + organization come from the persisted session (self-hosted
    # forks override api_url there), falling back to the session defaults.
    from surfaces.cli.contracts.session_contract import PraxisSession

    session = PraxisSession.load(data_dir)
    api_url = (session.api_url if session else "https://api.praxis.in").rstrip("/")
    organization = session.organization if session else "praxis-ai"
    try:
        url = f"{api_url}/auth/token"
        req = urllib.request.Request(
            url,
            data=json.dumps({"organization": organization}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {user_token}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            inst_token = data.get("installation_token")
            if inst_token:
                return inst_token
    except Exception:
        # Fallback to general user token if backend is offline or unreachable
        pass

    return user_token

