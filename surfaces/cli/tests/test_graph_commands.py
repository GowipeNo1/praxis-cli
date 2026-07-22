from typer.testing import CliRunner
from surfaces.cli.app import app

runner = CliRunner()

def test_graph_command():
    result = runner.invoke(app, ["graph", "auth"])
    assert result.exit_code == 0
    assert "Praxis Knowledge Graph" in result.output
    assert "OAuth Device Flow" in result.output
