"""Tests for Sprint 31 Identity & Workspace:
  - UserIdentity contract
  - IdentityService (create, load, exists, clear, update, validation)
  - praxis login, logout, whoami CLI commands
"""
from __future__ import annotations
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from surfaces.cli.commands.login  import app as login_app
from surfaces.cli.commands.logout import app as logout_app
from surfaces.cli.commands.whoami import app as whoami_app
from surfaces.cli.contracts.identity_contract import UserIdentity, WorkspaceType
from surfaces.cli.services.identity_service import IdentityService
from surfaces.cli.core.errors import (
    IdentityError,
    IdentityNotFoundError,
    IdentityAlreadyExistsError,
)


# ══════════════════════════════════════════════════════════════════════════════
# Fixtures
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def data_dir(tmp_path) -> Path:
    return tmp_path / ".praxis"


@pytest.fixture
def svc(data_dir) -> IdentityService:
    return IdentityService(data_dir)


@pytest.fixture
def created_identity(svc) -> UserIdentity:
    return svc.create(name="Alex Smith", email="alex@acme.com")


def _make_container(tmp_path):
    c = MagicMock()
    c.context.workspace_dir = tmp_path / ".praxis"
    return c


# ══════════════════════════════════════════════════════════════════════════════
# UserIdentity contract
# ══════════════════════════════════════════════════════════════════════════════

class TestUserIdentity:
    def test_display_name_no_org(self):
        u = UserIdentity(
            name="Alex", email="alex@x.com", device_id="abc",
            workspace_type=WorkspaceType.INDIVIDUAL,
        )
        assert u.display_name == "Alex"

    def test_display_name_with_org(self):
        u = UserIdentity(
            name="Alex", email="alex@x.com", device_id="abc",
            workspace_type=WorkspaceType.ORGANIZATION,
            organization="Acme Inc",
        )
        assert u.display_name == "Alex (Acme Inc)"

    def test_is_organization_true(self):
        u = UserIdentity(
            name="Alex", email="a@b.com", device_id="d",
            workspace_type=WorkspaceType.ORGANIZATION,
        )
        assert u.is_organization is True

    def test_is_organization_false(self):
        u = UserIdentity(
            name="Alex", email="a@b.com", device_id="d",
            workspace_type=WorkspaceType.INDIVIDUAL,
        )
        assert u.is_organization is False

    def test_is_cloud_linked_false_by_default(self):
        u = UserIdentity(name="Alex", email="a@b.com", device_id="d")
        assert u.is_cloud_linked is False

    def test_is_cloud_linked_true_when_set(self):
        u = UserIdentity(
            name="Alex", email="a@b.com", device_id="d",
            cloud_user_id="cloud-123"
        )
        assert u.is_cloud_linked is True

    def test_to_dict_roundtrip(self):
        u = UserIdentity(
            name="Alex", email="a@b.com", device_id="d",
            workspace_type=WorkspaceType.ORGANIZATION,
            organization="Acme",
        )
        d = u.to_dict()
        assert d["workspace_type"] == "organization"
        u2 = UserIdentity.from_dict(d)
        assert u2.workspace_type == WorkspaceType.ORGANIZATION
        assert u2.organization == "Acme"

    def test_from_dict_ignores_unknown_keys(self):
        d = {"name": "X", "email": "x@x.com", "device_id": "d", "unknown_key": "val"}
        u = UserIdentity.from_dict(d)
        assert u.name == "X"

    def test_workspace_type_enum_from_string(self):
        d = {
            "name": "X", "email": "x@x.com", "device_id": "d",
            "workspace_type": "organization",
        }
        u = UserIdentity.from_dict(d)
        assert u.workspace_type == WorkspaceType.ORGANIZATION


# ══════════════════════════════════════════════════════════════════════════════
# IdentityService
# ══════════════════════════════════════════════════════════════════════════════

class TestIdentityService:
    def test_create_returns_identity(self, svc):
        identity = svc.create("Alex", "alex@acme.com")
        assert identity.name == "Alex"
        assert identity.email == "alex@acme.com"

    def test_create_generates_device_id(self, svc):
        identity = svc.create("Alex", "alex@acme.com")
        assert len(identity.device_id) == 36  # UUID4 format

    def test_create_device_id_is_unique(self, tmp_path):
        s1 = IdentityService(tmp_path / "a")
        s2 = IdentityService(tmp_path / "b")
        i1 = s1.create("Al", "al@x.com")
        i2 = s2.create("Bo", "bo@x.com")
        assert i1.device_id != i2.device_id

    def test_create_sets_created_at(self, svc):
        identity = svc.create("Alex", "alex@acme.com")
        assert identity.created_at != ""
        assert "T" in identity.created_at  # ISO format

    def test_create_with_org(self, svc):
        identity = svc.create(
            "Alex", "alex@acme.com",
            organization="Acme Inc",
            workspace_type=WorkspaceType.ORGANIZATION,
        )
        assert identity.organization == "Acme Inc"
        assert identity.workspace_type == WorkspaceType.ORGANIZATION

    def test_create_persists_to_disk(self, svc, data_dir):
        svc.create("Alex", "alex@acme.com")
        profile_path = data_dir / "profile.json"
        assert profile_path.exists()
        data = json.loads(profile_path.read_text())
        assert data["email"] == "alex@acme.com"

    def test_create_twice_raises(self, svc, created_identity):
        with pytest.raises(IdentityError, match="already exists"):
            svc.create("Bob", "bob@x.com")

    def test_load_returns_identity(self, svc, created_identity):
        loaded = svc.load()
        assert loaded.email == created_identity.email
        assert loaded.name == created_identity.name

    def test_load_raises_when_not_exists(self, svc):
        with pytest.raises(IdentityNotFoundError):
            svc.load()

    def test_exists_true_after_create(self, svc, created_identity):
        assert svc.exists() is True

    def test_exists_false_before_create(self, svc):
        assert svc.exists() is False

    def test_clear_removes_profile(self, svc, created_identity, data_dir):
        svc.clear()
        assert not (data_dir / "profile.json").exists()
        assert svc.exists() is False

    def test_clear_when_not_exists_is_noop(self, svc):
        svc.clear()  # should not raise

    def test_update_name(self, svc, created_identity):
        updated = svc.update(name="Alexandra Smith")
        assert updated.name == "Alexandra Smith"
        # Reload from disk to confirm persistence
        loaded = svc.load()
        assert loaded.name == "Alexandra Smith"

    def test_update_email(self, svc, created_identity):
        updated = svc.update(email="new@acme.com")
        assert updated.email == "new@acme.com"

    def test_update_rejects_disallowed_fields(self, svc, created_identity):
        with pytest.raises(IdentityError, match="cannot be updated"):
            svc.update(device_id="hacked")

    def test_email_normalised_to_lowercase(self, svc):
        identity = svc.create("Alex", "ALEX@ACME.COM")
        assert identity.email == "alex@acme.com"

    def test_name_stripped_of_whitespace(self, svc):
        identity = svc.create("  Alex  ", "alex@acme.com")
        assert identity.name == "Alex"

    # ── Validation ────────────────────────────────────────────────────────────

    def test_validate_empty_name_raises(self, svc):
        with pytest.raises(IdentityError, match="empty"):
            svc.create("", "a@b.com")

    def test_validate_short_name_raises(self, svc):
        with pytest.raises(IdentityError, match="2 character"):
            svc.create("A", "a@b.com")

    def test_validate_long_name_raises(self, svc):
        with pytest.raises(IdentityError, match="128 character"):
            svc.create("A" * 129, "a@b.com")

    def test_validate_invalid_email_raises(self, svc):
        with pytest.raises(IdentityError, match="valid email"):
            svc.create("Alex", "not-an-email")

    def test_validate_email_no_dot_raises(self, svc):
        with pytest.raises(IdentityError, match="valid email"):
            svc.create("Alex", "alex@nodomain")

    def test_validate_email_no_at_raises(self, svc):
        with pytest.raises(IdentityError, match="valid email"):
            svc.create("Alex", "alexacme.com")

    def test_validate_long_email_raises(self, svc):
        with pytest.raises(IdentityError, match="256 character"):
            svc.create("Alex", "a" * 252 + "@b.com")  # 259 chars total, exceeds 256


# ══════════════════════════════════════════════════════════════════════════════
# praxis login
# ══════════════════════════════════════════════════════════════════════════════

class TestLoginCommand:
    @patch("surfaces.cli.commands.login._run_github_login_and_create_identity")
    def test_login_runs_github_device_flow(self, mock_login, tmp_path):
        runner = CliRunner()
        result = runner.invoke(
            login_app,
            [],
            obj=_make_container(tmp_path),
        )
        assert result.exit_code == 0
        mock_login.assert_called_once()

    def test_login_already_logged_in(self, tmp_path):
        # Create identity to simulate already logged in
        svc = IdentityService(tmp_path / ".praxis")
        svc.create(name="Alex", email="alex@acme.com")

        runner = CliRunner()
        result = runner.invoke(
            login_app,
            [],
            obj=_make_container(tmp_path),
        )
        assert "Already logged in" in result.output
        assert result.exit_code == 0


# ══════════════════════════════════════════════════════════════════════════════
# praxis logout
# ══════════════════════════════════════════════════════════════════════════════

class TestLogoutCommand:
    def _login(self, tmp_path):
        svc = IdentityService(tmp_path / ".praxis")
        svc.create(name="Alex", email="alex@acme.com")

    def test_logout_removes_identity(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(logout_app, ["--yes"], obj=_make_container(tmp_path))
        assert result.exit_code == 0
        assert "✓ Logged out" in result.output

    def test_logout_shows_email(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(logout_app, ["--yes"], obj=_make_container(tmp_path))
        assert "alex@acme.com" in result.output

    def test_logout_when_not_logged_in(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(logout_app, ["--yes"], obj=_make_container(tmp_path))
        assert result.exit_code == 0
        assert "Not logged in" in result.output

    def test_logout_abort_on_no(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(logout_app, [], input="n\n", obj=_make_container(tmp_path))
        assert "Aborted" in result.output
        # Identity still exists
        svc = IdentityService(tmp_path / ".praxis")
        assert svc.exists() is True

    def test_logout_confirm_yes(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(logout_app, [], input="y\n", obj=_make_container(tmp_path))
        assert "✓ Logged out" in result.output


# ══════════════════════════════════════════════════════════════════════════════
# praxis whoami
# ══════════════════════════════════════════════════════════════════════════════

class TestWhoamiCommand:
    def _login(self, tmp_path, name="Alex", email="alex@acme.com"):
        svc = IdentityService(tmp_path / ".praxis")
        svc.create(name=name, email=email)

    def test_whoami_shows_name_email(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(whoami_app, [], obj=_make_container(tmp_path))
        assert result.exit_code == 0
        assert "Alex" in result.output
        assert "alex@acme.com" in result.output

    def test_whoami_shows_device_id(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(whoami_app, [], obj=_make_container(tmp_path))
        assert "Device ID" in result.output

    def test_whoami_shows_cloud_status(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(whoami_app, [], obj=_make_container(tmp_path))
        assert "Local only" in result.output or "Cloud" in result.output

    def test_whoami_not_logged_in(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(whoami_app, [], obj=_make_container(tmp_path))
        assert result.exit_code == 0
        assert "praxis login" in result.output

    def test_whoami_json_flag_logged_in(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        result = runner.invoke(whoami_app, ["--json"], obj=_make_container(tmp_path))
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["logged_in"] is True
        assert "email" in data
        assert "device_id" in data

    def test_whoami_json_flag_not_logged_in(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(whoami_app, ["--json"], obj=_make_container(tmp_path))
        data = json.loads(result.output)
        assert data["logged_in"] is False

    def test_whoami_json_masks_cloud_token(self, tmp_path):
        runner = CliRunner()
        self._login(tmp_path)
        # Manually inject a cloud token into profile
        profile = tmp_path / ".praxis" / "profile.json"
        d = json.loads(profile.read_text())
        d["cloud_token"] = "secret-token-abc"
        profile.write_text(json.dumps(d))
        result = runner.invoke(whoami_app, ["--json"], obj=_make_container(tmp_path))
        data = json.loads(result.output)
        assert data.get("cloud_token") == "***"
