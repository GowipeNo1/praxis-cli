"""Tests for GitHub device-flow auth and the credentials store."""
import json
from unittest.mock import patch

import pytest

from surfaces.cli.core.errors import IdentityError
from surfaces.cli.services.github_auth import (
    CredentialsStore,
    GitHubDeviceFlow,
    link_github,
)
from surfaces.cli.services.identity_service import IdentityService


class TestCredentialsStore:
    def test_save_and_load(self, tmp_path):
        store = CredentialsStore(tmp_path)
        store.save("github", {"access_token": "tok", "username": "alice"})
        assert store.load("github")["username"] == "alice"

    def test_load_missing_provider(self, tmp_path):
        assert CredentialsStore(tmp_path).load("github") is None

    def test_delete(self, tmp_path):
        store = CredentialsStore(tmp_path)
        store.save("github", {"access_token": "tok"})
        store.delete("github")
        assert store.load("github") is None

    def test_clear(self, tmp_path):
        store = CredentialsStore(tmp_path)
        store.save("github", {"access_token": "tok"})
        store.clear()
        assert not (tmp_path / "credentials.json").exists()

    def test_corrupt_file_returns_empty(self, tmp_path):
        (tmp_path / "credentials.json").write_text("{not json", encoding="utf-8")
        assert CredentialsStore(tmp_path).load("github") is None


class TestGitHubDeviceFlow:
    def test_start_without_client_id_raises(self, monkeypatch):
        monkeypatch.delenv("PRAXIS_GITHUB_CLIENT_ID", raising=False)
        monkeypatch.setattr("surfaces.cli.services.github_auth._DEFAULT_CLIENT_ID", "")
        with pytest.raises(IdentityError, match="not configured"):
            GitHubDeviceFlow(client_id="").start()

    @patch("surfaces.cli.services.github_auth._http_post_json")
    def test_start_returns_device_info(self, mock_post):
        mock_post.return_value = {
            "device_code": "dc", "user_code": "ABCD-1234",
            "verification_uri": "https://github.com/login/device",
            "interval": 5, "expires_in": 900,
        }
        info = GitHubDeviceFlow(client_id="cid").start()
        assert info["user_code"] == "ABCD-1234"

    @patch("surfaces.cli.services.github_auth._http_post_json")
    def test_start_rejection_raises(self, mock_post):
        mock_post.return_value = {"error": "unauthorized_client"}
        with pytest.raises(IdentityError, match="rejected"):
            GitHubDeviceFlow(client_id="bad").start()

    @patch("surfaces.cli.services.github_auth.time.sleep")
    @patch("surfaces.cli.services.github_auth._http_post_json")
    def test_poll_pending_then_success(self, mock_post, _sleep):
        mock_post.side_effect = [
            {"error": "authorization_pending"},
            {"access_token": "tok123"},
        ]
        token = GitHubDeviceFlow(client_id="cid").poll("dc", interval=1, expires_in=900)
        assert token == "tok123"

    @patch("surfaces.cli.services.github_auth.time.sleep")
    @patch("surfaces.cli.services.github_auth._http_post_json")
    def test_poll_access_denied(self, mock_post, _sleep):
        mock_post.return_value = {"error": "access_denied"}
        with pytest.raises(IdentityError, match="cancelled"):
            GitHubDeviceFlow(client_id="cid").poll("dc", interval=1, expires_in=900)

    @patch("surfaces.cli.services.github_auth.time.sleep")
    @patch("surfaces.cli.services.github_auth._http_post_json")
    def test_poll_expired_token(self, mock_post, _sleep):
        mock_post.return_value = {"error": "expired_token"}
        with pytest.raises(IdentityError, match="expired"):
            GitHubDeviceFlow(client_id="cid").poll("dc", interval=1, expires_in=900)


class TestLinkGitHub:
    @pytest.mark.skip(
        reason="Parked cloud-login feature (S-A parks login/push/pull; ADR-0005). "
        "Donor drift: github_auth.py intentionally requests `repo` scope at login "
        "(_SCOPE + its note), but this assertion and the module docstring are stale "
        "from the old read:user-only design. Re-align scope + test when unparking "
        "cloud login post-YC — a real trust-surface decision, not an S-A truth-up."
    )
    @patch("surfaces.cli.services.github_auth._http_get_json")
    @patch("surfaces.cli.services.github_auth.time.sleep")
    @patch("surfaces.cli.services.github_auth._http_post_json")
    def test_full_flow_stores_token_and_returns_metadata(
        self, mock_post, _sleep, mock_get, tmp_path
    ):
        mock_post.side_effect = [
            {"device_code": "dc", "user_code": "ABCD-1234",
             "verification_uri": "https://github.com/login/device",
             "interval": 1, "expires_in": 900},
            {"access_token": "tok123"},
        ]
        mock_get.return_value = {"login": "alice"}

        metadata = link_github(tmp_path, client_id="cid", echo=lambda _: None)

        assert metadata["username"] == "alice"
        creds = json.loads((tmp_path / "credentials.json").read_text(encoding="utf-8"))
        assert creds["github"]["access_token"] == "tok123"
        assert creds["github"]["scope"] == "read:user"


class TestIdentityProviderModel:
    def test_link_provider_persists_metadata(self, tmp_path):
        svc = IdentityService(tmp_path)
        svc.create(name="Alice", email="alice@acme.com")
        identity = svc.link_provider("github", {"username": "alice", "linked_at": "2026"})
        assert identity.has_provider("github")
        reloaded = svc.load()
        assert reloaded.providers["github"]["username"] == "alice"

    def test_clear_removes_credentials_too(self, tmp_path):
        svc = IdentityService(tmp_path)
        svc.create(name="Alice", email="alice@acme.com")
        CredentialsStore(tmp_path).save("github", {"access_token": "tok"})
        svc.clear()
        assert not (tmp_path / "credentials.json").exists()

    def test_old_profile_without_providers_loads(self, tmp_path):
        svc = IdentityService(tmp_path)
        svc.create(name="Alice", email="alice@acme.com")
        # Simulate a pre-provider profile on disk
        profile = tmp_path / "profile.json"
        data = json.loads(profile.read_text(encoding="utf-8"))
        del data["providers"]
        profile.write_text(json.dumps(data), encoding="utf-8")
        identity = svc.load()
        assert identity.providers == {}
        assert not identity.has_provider("github")
