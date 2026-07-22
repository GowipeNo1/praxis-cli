import pytest
from pathlib import Path
from surfaces.cli.services.github_app_config import GitHubAppConfigService


@pytest.fixture
def data_dir(tmp_path) -> Path:
    return tmp_path / ".praxis"


@pytest.fixture
def svc(data_dir) -> GitHubAppConfigService:
    return GitHubAppConfigService(data_dir)


class TestGitHubAppConfigService:
    def test_save_and_load(self, svc, data_dir):
        assert svc.exists() is False
        
        svc.save(
            app_id="123456",
            client_id="Iv1.xxxx",
            private_key_pem="-----BEGIN RSA PRIVATE KEY-----...",
            webhook_secret="shh_secret"
        )
        
        assert svc.exists() is True
        config = svc.load()
        assert config["app_id"] == "123456"
        assert config["client_id"] == "Iv1.xxxx"
        assert config["private_key_pem"] == "-----BEGIN RSA PRIVATE KEY-----..."
        assert config["webhook_secret"] == "shh_secret"

    def test_load_missing_returns_empty(self, svc):
        assert svc.load() == {}

    def test_clear_removes_file(self, svc, data_dir):
        svc.save("1", "2", "3")
        assert (data_dir / "github_app.json").exists()
        
        svc.clear()
        assert svc.exists() is False
        assert not (data_dir / "github_app.json").exists()

    def test_clear_missing_is_noop(self, svc):
        svc.clear()  # should not raise
