import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from surfaces.cli.contracts.session_contract import PraxisSession
from surfaces.cli.services.praxis_api_client import PraxisAPIClient
from surfaces.cli.core.errors import BrainError


@pytest.fixture
def data_dir(tmp_path) -> Path:
    return tmp_path


@pytest.fixture
def session(data_dir) -> PraxisSession:
    s = PraxisSession(
        workspace_id="ws_test123",
        session_token="praxis_session_abc",
        api_url="https://api.praxis.in",
    )
    s.save(data_dir)
    return s


@pytest.fixture
def client(data_dir) -> PraxisAPIClient:
    return PraxisAPIClient(data_dir)


class TestPraxisSession:
    def test_save_and_load(self, data_dir):
        session = PraxisSession(
            workspace_id="ws_abc",
            session_token="tok_123",
            api_url="https://api.praxis.in",
            organization="praxis-ai",
        )
        session.save(data_dir)
        loaded = PraxisSession.load(data_dir)
        assert loaded is not None
        assert loaded.workspace_id == "ws_abc"
        assert loaded.session_token == "tok_123"
        assert loaded.api_url == "https://api.praxis.in"

    def test_load_missing_returns_none(self, data_dir):
        assert PraxisSession.load(data_dir) is None

    def test_clear(self, data_dir, session):
        assert PraxisSession.load(data_dir) is not None
        PraxisSession.clear(data_dir)
        assert PraxisSession.load(data_dir) is None

    def test_load_corrupt_returns_none(self, data_dir):
        (data_dir / "session.json").write_text("not json{{", encoding="utf-8")
        assert PraxisSession.load(data_dir) is None


class TestPraxisAPIClientAuth:
    def test_is_authenticated_true(self, client, session):
        assert client.is_authenticated() is True

    def test_is_authenticated_false(self, data_dir):
        client = PraxisAPIClient(data_dir)
        assert client.is_authenticated() is False

    def test_requires_session_raises_if_missing(self, data_dir):
        client = PraxisAPIClient(data_dir)
        with pytest.raises(BrainError, match="Not logged in"):
            client.verify_session()


class TestPraxisAPIClientPush:
    @patch("urllib.request.urlopen")
    def test_push_brain_success(self, mock_urlopen, client, session, tmp_path):
        brain_dir = tmp_path / "brain"
        brain_dir.mkdir()
        (brain_dir / "manifest.json").write_text('{"workspace": {"id": "ws_test"}}')
        (brain_dir / "knowledge.json").write_text('{"claims": []}')

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "success": True,
            "repo_url": "https://github.com/praxis-ai/brain-ws_test123",
            "commit_sha": "abc123",
            "detail": "pushed",
        }).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        result = client.push_brain("ws_test123", brain_dir, "test push")
        assert result["success"] is True
        assert "praxis-ai" in result["repo_url"]
        assert result["commit_sha"] == "abc123"

        mock_urlopen.assert_called_once()
        req = mock_urlopen.call_args[0][0]
        assert req.get_header("X-brain-manifest") == '{"workspace":{"id":"ws_test"}}'

    def test_push_brain_missing_dir_raises(self, client, session, tmp_path):
        with pytest.raises(BrainError, match="No brain artifact"):
            client.push_brain("ws_test123", tmp_path / "nonexistent", "test")

    @patch("urllib.request.urlopen")
    def test_get_brain_status(self, mock_urlopen, client, session):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "exists": True,
            "accessible": True,
            "repo_url": "https://github.com/praxis-ai/brain-ws_test123",
            "detail": "reachable",
        }).encode("utf-8")
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        result = client.get_brain_status("ws_test123")
        assert result["exists"] is True
        assert result["accessible"] is True
