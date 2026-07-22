from typer.testing import CliRunner
from surfaces.cli.app import app

runner = CliRunner()

def test_banner_command():
    result = runner.invoke(app, ["banner"])
    assert result.exit_code == 0
    assert "Praxis" in result.output
    assert "Getting Started Checklist" in result.output

def test_top_level_banner_on_no_args():
    result = runner.invoke(app, [])
    assert result.exit_code == 0
    assert "Praxis" in result.output
