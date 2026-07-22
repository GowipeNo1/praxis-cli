from typer.testing import CliRunner
from surfaces.cli.app import app

runner = CliRunner()


def test_explain_command():
    result = runner.invoke(app, ["explain", "auth"])
    assert result.exit_code == 0
    assert "Praxis Brain Explanation" in result.output
