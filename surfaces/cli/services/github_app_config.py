"""GitHubAppConfigService — manages local configuration for the Praxis GitHub App.

Stores the App ID, Client ID, Private Key PEM, and Webhook Secret locally
at ~/.praxis/github_app.json (permissions: 0600).
"""
from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

_APP_CONFIG_FILE = "github_app.json"


class GitHubAppConfigService:
    def __init__(self, data_dir: Path):
        self._data_dir = Path(data_dir)
        self._config_path = self._data_dir / _APP_CONFIG_FILE

    def save(
        self,
        app_id: str,
        client_id: str,
        private_key_pem: str,
        webhook_secret: Optional[str] = None,
    ) -> None:
        """Save GitHub App configuration details safely."""
        data = {
            "app_id": app_id.strip(),
            "client_id": client_id.strip(),
            "private_key_pem": private_key_pem.strip(),
            "webhook_secret": webhook_secret.strip() if webhook_secret else None,
        }
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._config_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        try:
            os.chmod(self._config_path, 0o600)
        except OSError:
            pass

    def load(self) -> Dict[str, Any]:
        """Load the GitHub App configuration. Returns empty dict if missing/corrupt."""
        if not self._config_path.exists():
            return {}
        try:
            return json.loads(self._config_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def exists(self) -> bool:
        """Return True if the App configuration exists."""
        return self._config_path.exists()

    def clear(self) -> None:
        """Remove the local GitHub App configuration."""
        if self._config_path.exists():
            self._config_path.unlink()
