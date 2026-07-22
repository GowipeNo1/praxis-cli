import sys
import pytest
from unittest.mock import patch
from surfaces.cli.main import run
from surfaces.cli.core.errors import CLIError, ConfigurationError

def test_main_success():
    with patch("surfaces.cli.main.app") as mock_app:
        mock_app.return_value = None
        # run() runs without exceptions, shouldn't call sys.exit
        run()

def test_main_cli_error():
    with patch("surfaces.cli.main.app", side_effect=ConfigurationError("Corrupt config")):
        with pytest.raises(SystemExit) as exc_info:
            run()
        assert exc_info.value.code == 3

def test_main_unexpected_error():
    with patch("surfaces.cli.main.app", side_effect=RuntimeError("Unexpected failure")):
        with pytest.raises(SystemExit) as exc_info:
            run()
        assert exc_info.value.code == 1
