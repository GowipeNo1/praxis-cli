"""PraxisSession contract — the cloud session credential stored locally.

This is the only credential the CLI persists after `praxis login`.
It contains no GitHub secrets; all GitHub App operations are mediated
by the Praxis backend (ADR-054).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

_SESSION_FILE = "session.json"


@dataclass
class PraxisSession:
    workspace_id: str
    session_token: str
    api_url: str = "https://api.praxis.in"
    organization: str = "praxis-ai"
    expires_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "workspace_id": self.workspace_id,
            "session_token": self.session_token,
            "api_url": self.api_url,
            "organization": self.organization,
            "expires_at": self.expires_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PraxisSession":
        return cls(
            workspace_id=data["workspace_id"],
            session_token=data["session_token"],
            api_url=data.get("api_url", "https://api.praxis.in"),
            organization=data.get("organization", "praxis-ai"),
            expires_at=data.get("expires_at"),
        )

    def save(self, data_dir: Path) -> None:
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        path = data_dir / _SESSION_FILE
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass

    @classmethod
    def load(cls, data_dir: Path) -> Optional["PraxisSession"]:
        path = Path(data_dir) / _SESSION_FILE
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls.from_dict(data)
        except (json.JSONDecodeError, KeyError, OSError):
            return None

    @classmethod
    def clear(cls, data_dir: Path) -> None:
        path = Path(data_dir) / _SESSION_FILE
        if path.exists():
            path.unlink()
