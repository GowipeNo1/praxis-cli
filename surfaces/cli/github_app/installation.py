import json
import urllib.request
import urllib.parse
from typing import Any, Dict, List

def get_installations(jwt_token: str) -> List[Dict[str, Any]]:
    """Fetch all installations for the GitHub App."""
    url = "https://api.github.com/app/installations"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {jwt_token}",
            "User-Agent": "Praxis-CLI",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

def find_installation_id(installations: List[Dict[str, Any]], target: str) -> int:
    """Find the installation ID for the specified target (org or user account)."""
    for inst in installations:
        account = inst.get("account", {})
        if account.get("login", "").lower() == target.lower():
            return inst["id"]
    raise ValueError(f"No installation found for account '{target}'.")
