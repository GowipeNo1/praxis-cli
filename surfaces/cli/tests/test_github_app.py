import json
from unittest.mock import patch, MagicMock
import pytest
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

from surfaces.cli.github_app.jwt import generate_app_jwt
from surfaces.cli.github_app.installation import get_installations, find_installation_id
from surfaces.cli.github_app.auth import exchange_installation_token


@pytest.fixture(scope="module")
def private_key_pem() -> str:
    """Generate a temporary RSA private key for testing JWT signatures."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")


class TestGitHubAppAuth:
    def test_generate_app_jwt(self, private_key_pem):
        app_id = "123456"
        token = generate_app_jwt(app_id, private_key_pem)
        assert token != ""
        
        # Verify and decode JWT
        decoded = jwt.decode(token, options={"verify_signature": False})
        assert decoded["iss"] == app_id
        assert "iat" in decoded
        assert "exp" in decoded

    def test_find_installation_id_success(self):
        installations = [
            {"id": 100, "account": {"login": "acme"}},
            {"id": 200, "account": {"login": "praxis-ai"}},
        ]
        assert find_installation_id(installations, "praxis-ai") == 200
        assert find_installation_id(installations, "ACME") == 100

    def test_find_installation_id_missing_raises(self):
        installations = [
            {"id": 100, "account": {"login": "acme"}},
        ]
        with pytest.raises(ValueError, match="No installation found"):
            find_installation_id(installations, "praxis-ai")

    @patch("urllib.request.urlopen")
    def test_get_installations(self, mock_urlopen):
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps([
            {"id": 200, "account": {"login": "praxis-ai"}}
        ]).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_response

        installations = get_installations("jwt_token_abc")
        assert len(installations) == 1
        assert installations[0]["id"] == 200

    @patch("urllib.request.urlopen")
    def test_exchange_installation_token(self, mock_urlopen):
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            "token": "ghs_installation_token_xyz",
            "expires_at": "2026-07-19T23:59:59Z"
        }).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_response

        res = exchange_installation_token("jwt_token_abc", 200, permissions={"contents": "write"})
        assert res["token"] == "ghs_installation_token_xyz"
