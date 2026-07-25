import pathlib
import json
import pytest
from unittest.mock import patch
from surfaces.cli.core.config import ConfigRepository
from surfaces.cli.core.errors import ConfigurationError, ValidationError
from surfaces.cli.services.config_service import ConfigService
from surfaces.cli.services.update_service import current_version
from typer.testing import CliRunner
from surfaces.cli.app import app

runner = CliRunner()

def test_config_defaults(tmp_path):
    config_file = tmp_path / "config.json"
    mgr = ConfigRepository(config_path=config_file)
    data = mgr.load()
    # The version is the installed package's, not a hardcoded literal (S-R2).
    assert data["version"] == current_version()
    assert data["logging_level"] == "INFO"
    assert config_file.exists()

def test_config_service_set_get(tmp_path):
    config_file = tmp_path / "config.json"
    mgr = ConfigRepository(config_path=config_file)
    service = ConfigService(mgr)
    
    service.set_value("logging_level", "DEBUG")
    assert service.get_value("logging_level") == "DEBUG"
    
    # Reload and check persistency
    mgr2 = ConfigRepository(config_path=config_file)
    service2 = ConfigService(mgr2)
    assert service2.get_value("logging_level") == "DEBUG"

def test_config_service_invalid_key(tmp_path):
    config_file = tmp_path / "config.json"
    mgr = ConfigRepository(config_path=config_file)
    service = ConfigService(mgr)
    with pytest.raises(ValidationError):
        service.set_value("non_existent_key", "value")

def test_config_service_invalid_type(tmp_path):
    config_file = tmp_path / "config.json"
    mgr = ConfigRepository(config_path=config_file)
    service = ConfigService(mgr)
    with pytest.raises(ValidationError):
        # telemetry_enabled is boolean, passing float should fail
        service.set_value("telemetry_enabled", "not-a-boolean")

def test_config_corrupted(tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text("corrupted json{", encoding="utf-8")
    mgr = ConfigRepository(config_path=config_file)
    with pytest.raises(ConfigurationError):
        mgr.load()

def test_config_commands(tmp_path):
    with patch("surfaces.cli.core.config.get_config_path", return_value=tmp_path / "config.json"):
        result = runner.invoke(app, ["config", "list"])
        assert result.exit_code == 0
        assert f"version: {current_version()}" in result.output
        
        result_set = runner.invoke(app, ["config", "set", "logging_level", "DEBUG"])
        assert result_set.exit_code == 0
        assert "Set 'logging_level' to: DEBUG" in result_set.output
        
        result_get = runner.invoke(app, ["config", "get", "logging_level"])
        assert result_get.exit_code == 0
        assert "DEBUG" in result_get.output.strip()


def test_config_set_app(tmp_path):
    key_file = tmp_path / "private_key.pem"
    key_file.write_text("-----BEGIN RSA PRIVATE KEY-----...", encoding="utf-8")
    
    from surfaces.cli.app import container
    orig_dir = container.context.workspace_dir
    container.context.workspace_dir = tmp_path
    try:
        result = runner.invoke(app, [
            "config", "set-app",
            "--app-id", "999888",
            "--client-id", "Iv1.clientid123",
            "--private-key", str(key_file),
            "--webhook-secret", "websec99"
        ])
        assert result.exit_code == 0
        assert "Successfully configured GitHub App credentials!" in result.output
        
        # Verify stored config file
        stored_file = tmp_path / "github_app.json"
        assert stored_file.exists()
        data = json.loads(stored_file.read_text(encoding="utf-8"))
        assert data["app_id"] == "999888"
        assert data["client_id"] == "Iv1.clientid123"
        assert data["private_key_pem"] == "-----BEGIN RSA PRIVATE KEY-----..."
        assert data["webhook_secret"] == "websec99"
    finally:
        container.context.workspace_dir = orig_dir


def test_config_set_app_missing_key_file(tmp_path):
    from surfaces.cli.app import container
    orig_dir = container.context.workspace_dir
    container.context.workspace_dir = tmp_path
    try:
        result = runner.invoke(app, [
            "config", "set-app",
            "--app-id", "999888",
            "--client-id", "Iv1.clientid123",
            "--private-key", str(tmp_path / "non_existent.pem")
        ])
        assert result.exit_code != 0
        assert "Private key file not found" in result.output
    finally:
        container.context.workspace_dir = orig_dir


