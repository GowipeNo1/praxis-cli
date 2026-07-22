import time
import jwt

def generate_app_jwt(app_id: str, private_key_pem: str) -> str:
    """Generate a JWT for GitHub App authentication."""
    now = int(time.time())
    payload = {
        # Issued at time, 60 seconds in the past to allow for clock drift
        "iat": now - 60,
        # JWT expiration time (10 minutes maximum)
        "exp": now + 600,
        # GitHub App's identifier
        "iss": str(app_id),
    }
    return jwt.encode(payload, private_key_pem, algorithm="RS256")
