from typer.testing import CliRunner
from surfaces.cli.app import app
from surfaces.cli.commands.version import _cli_version

runner = CliRunner()

def test_version_command():
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "Praxis CLI" in result.output
    assert f"Version:    {_cli_version()}" in result.output
