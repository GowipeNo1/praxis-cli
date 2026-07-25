"""T4 regression: status must show the real active workspace and must not
report an entity count that contradicts the sealed brain."""
import json
from types import SimpleNamespace
from unittest.mock import patch
from typer.testing import CliRunner
from surfaces.cli.app import app, container

runner = CliRunner()


def _fake_brain(nodes: int, claims: int):
    manifest = SimpleNamespace(
        knowledge_nodes=nodes, claims=claims,
        brain_hash="deadbeefcafef00d1122", generated_at="2026-07-25T00:00:00Z",
        repositories=[SimpleNamespace(id="acme/widgets")],
    )
    return SimpleNamespace(manifest=manifest)


def test_status_single_sources_entity_count_from_brain(tmp_path):
    """Knowledge count agrees with the Brain (no 0-vs-3 contradiction)."""
    brain_dir = tmp_path / "brain"
    brain_dir.mkdir()
    (brain_dir / "manifest.json").write_text("{}", encoding="utf-8")

    with patch.object(container, "get_brain_dir", return_value=brain_dir), \
         patch.object(container, "get_active_workspace_name", return_value="prod"), \
         patch("surfaces.cli.runtime.brain.artifact.load_artifact",
               return_value=_fake_brain(nodes=3, claims=5)):
        result = runner.invoke(app, ["status", "--json"])

    assert result.exit_code == 0, result.output
    summary = json.loads(result.output)
    assert summary["brain"]["entities"] == 3
    assert summary["knowledge_entities"] == summary["brain"]["entities"]


def test_status_shows_real_active_workspace(tmp_path):
    """No --workspace flag → the active workspace, not a hardcoded 'default'."""
    with patch.object(container, "get_active_workspace_name", return_value="prod"):
        result = runner.invoke(app, ["status", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["workspace"] == "prod"
