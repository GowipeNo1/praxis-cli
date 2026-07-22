import json
import urllib.request
import urllib.parse
from typing import Any, Dict

def exchange_installation_token(
    jwt_token: str,
    installation_id: int,
    permissions: Dict[str, str] = None,
) -> Dict[str, Any]:
    """Exchange the App JWT for a scoped Installation Access Token."""
    url = f"https://api.github.com/app/installations/{installation_id}/access_tokens"
    data = {}
    if permissions:
        data["permissions"] = permissions
    body = json.dumps(data).encode("utf-8")
    
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "User-Agent": "Praxis-CLI",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))
