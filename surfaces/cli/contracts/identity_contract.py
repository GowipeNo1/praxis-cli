"""UserIdentity contract — the offline-first identity model for Praxis.

In v1, identity is fully local:
  - No OAuth, no cloud account required
  - A device_id (UUID4) is generated on first login
  - The identity can be promoted to a cloud account in Sprint 41 (Cloud Sync)

The workspace_type field drives future RBAC:
  - INDIVIDUAL: personal workspace, single user
  - ORGANIZATION: shared workspace, multiple users, future RBAC
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, field
from enum import Enum
from typing import Any, Dict, Optional


class WorkspaceType(str, Enum):
    INDIVIDUAL = "individual"
    ORGANIZATION = "organization"


@dataclass
class UserIdentity:
    """Offline-first user identity. Stored at ~/.praxis/profile.json."""
    name: str
    email: str
    device_id: str
    workspace_type: WorkspaceType = WorkspaceType.INDIVIDUAL
    organization: Optional[str] = None
    created_at: str = ""
    version: str = "1.0"

    # Cloud fields — populated in Sprint 41 (Cloud Sync)
    cloud_user_id: Optional[str] = None
    cloud_token: Optional[str] = None

    # Linked auth providers — non-secret metadata only (tokens live in
    # ~/.praxis/credentials.json, never in the profile).
    # Shape: {"github": {"username": ..., "linked_at": ...}}
    providers: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["workspace_type"] = self.workspace_type.value
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserIdentity":
        valid = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid}
        wt = filtered.get("workspace_type", WorkspaceType.INDIVIDUAL.value)
        if isinstance(wt, str):
            filtered["workspace_type"] = WorkspaceType(wt)
        return cls(**filtered)

    @property
    def display_name(self) -> str:
        if self.organization:
            return f"{self.name} ({self.organization})"
        return self.name

    @property
    def is_organization(self) -> bool:
        return self.workspace_type == WorkspaceType.ORGANIZATION

    @property
    def is_cloud_linked(self) -> bool:
        return bool(self.cloud_user_id)

    def has_provider(self, name: str) -> bool:
        return name in self.providers
