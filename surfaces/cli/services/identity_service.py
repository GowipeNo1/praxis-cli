"""IdentityService — manages local user identity for Praxis CLI.

Storage layout:
  ~/.praxis/profile.json     — UserIdentity (name, email, org, device_id)

Security notes:
  - device_id is a random UUID4 generated once on first login
  - No passwords, no OAuth tokens stored in v1
  - cloud_token (Sprint 41) will use system keyring if available, else file
"""
from __future__ import annotations
import datetime
import json
import uuid
from pathlib import Path
from typing import Optional

from surfaces.cli.contracts.identity_contract import UserIdentity, WorkspaceType
from surfaces.cli.core.errors import IdentityError, IdentityNotFoundError


_PROFILE_FILE = "profile.json"


class IdentityService:
    """Manages the local user identity stored at ~/.praxis/profile.json."""

    def __init__(self, data_dir: Path):
        """
        Args:
            data_dir: The Praxis data directory (~/.praxis or equivalent).
        """
        self._data_dir = Path(data_dir)
        self._profile_path = self._data_dir / _PROFILE_FILE

    # ── Core operations ───────────────────────────────────────────────────────

    def create(
        self,
        name: str,
        email: str,
        organization: Optional[str] = None,
        workspace_type: WorkspaceType = WorkspaceType.INDIVIDUAL,
    ) -> UserIdentity:
        """Create and persist a new local identity.

        Raises:
            IdentityError: if identity already exists (use clear() first).
        """
        if self._profile_path.exists():
            raise IdentityError(
                "Identity already exists. Run `praxis logout` before logging in again."
            )

        self._validate_name(name)
        self._validate_email(email)

        identity = UserIdentity(
            name=name.strip(),
            email=email.strip().lower(),
            device_id=str(uuid.uuid4()),
            workspace_type=workspace_type,
            organization=organization.strip() if organization else None,
            created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )

        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._profile_path.write_text(
            json.dumps(identity.to_dict(), indent=2), encoding="utf-8"
        )
        return identity

    def load(self) -> UserIdentity:
        """Load the current local identity.

        Raises:
            IdentityNotFoundError: if no identity exists.
        """
        if not self._profile_path.exists():
            raise IdentityNotFoundError(
                "No identity found. Run `praxis login` to create one."
            )
        data = json.loads(self._profile_path.read_text(encoding="utf-8"))
        return UserIdentity.from_dict(data)

    def exists(self) -> bool:
        """Return True if a local identity exists."""
        return self._profile_path.exists()

    def clear(self) -> None:
        """Remove the local identity and any stored provider credentials (logout)."""
        if self._profile_path.exists():
            self._profile_path.unlink()
        from surfaces.cli.services.github_auth import CredentialsStore
        CredentialsStore(self._data_dir).clear()

    def link_provider(self, name: str, metadata: dict) -> UserIdentity:
        """Attach non-secret provider metadata to the profile.

        Tokens must go through CredentialsStore, never through here.
        """
        identity = self.load()
        identity.providers[name] = metadata
        self._profile_path.write_text(
            json.dumps(identity.to_dict(), indent=2), encoding="utf-8"
        )
        return identity

    def update(self, **kwargs) -> UserIdentity:
        """Update fields on the existing identity."""
        identity = self.load()
        allowed = {"name", "email", "organization", "workspace_type"}
        for k, v in kwargs.items():
            if k not in allowed:
                raise IdentityError(f"Field '{k}' cannot be updated via update().")
            if k == "name":
                self._validate_name(v)
            if k == "email":
                self._validate_email(v)
            if k == "workspace_type" and isinstance(v, str):
                v = WorkspaceType(v)
            setattr(identity, k, v)
        self._profile_path.write_text(
            json.dumps(identity.to_dict(), indent=2), encoding="utf-8"
        )
        return identity

    # ── Validation ────────────────────────────────────────────────────────────

    @staticmethod
    def _validate_name(name: str) -> None:
        if not name or not name.strip():
            raise IdentityError("Name cannot be empty.")
        if len(name.strip()) < 2:
            raise IdentityError("Name must be at least 2 characters.")
        if len(name.strip()) > 128:
            raise IdentityError("Name must be 128 characters or fewer.")

    @staticmethod
    def _validate_email(email: str) -> None:
        if not email or "@" not in email or "." not in email.split("@")[-1]:
            raise IdentityError(f"'{email}' is not a valid email address.")
        if len(email.strip()) > 256:
            raise IdentityError("Email must be 256 characters or fewer.")
