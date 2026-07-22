from typer.testing import CliRunner
from surfaces.cli.app import app

runner = CliRunner()


def test_brain_inspect_command():
    result = runner.invoke(app, ["brain", "inspect"])
    assert result.exit_code == 0
    assert "Praxis Company Brain Inspector" in result.output


def test_brain_diff_command():
    result = runner.invoke(app, ["brain", "diff"])
    assert result.exit_code == 0
    assert "Company Brain Diff" in result.output


def test_brain_export_command():
    result = runner.invoke(app, ["brain", "export", "-f", "mermaid"])
    assert result.exit_code == 0
    assert "Exporting" in result.output
