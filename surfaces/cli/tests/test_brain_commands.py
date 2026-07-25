"""brain inspect/diff/export against a real sealed artifact.

These used to read whatever brain happened to exist on the machine, so inspect/export
failed on any clean checkout. They now seed their own brain (same pattern as
test_graph_commands.py).
"""
from typer.testing import CliRunner

from surfaces.cli.app import app
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract

runner = CliRunner()


def _seed_brain(tmp_path, monkeypatch):
    brain = tmp_path / "brain"
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain))
    write_artifact(
        brain, workspace_id="ws", workspace_name="ws", repositories=[],
        entities=[EntityContract(id="e1", name="AuthService", kind="Class",
                                 repository="repo", document="src/auth.py",
                                 chunk="c1", evidence_id="ev1", metadata={})],
        claims=[ClaimContract(id="cl1", subject="repo", predicate="defines",
                              object="AuthService", confidence=0.9,
                              evidence="ev1", metadata={})],
        relationships=[],
    )


def test_brain_inspect_command(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch)
    result = runner.invoke(app, ["brain", "inspect"])
    assert result.exit_code == 0
    assert "Praxis Company Brain Inspector" in result.output


def test_brain_diff_command(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch)
    result = runner.invoke(app, ["brain", "diff"])
    assert result.exit_code == 0
    assert "Company Brain Diff" in result.output


def test_brain_export_command(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch)
    result = runner.invoke(app, ["brain", "export", "-f", "mermaid"])
    assert result.exit_code == 0
    assert "Exporting" in result.output
