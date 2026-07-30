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
         patch("praxis.brain.artifact.load_artifact",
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


def test_status_breaks_executions_down_by_actor(tmp_path):
    """S-M1: a workspace is multiplayer, so the executions summary names who ran
    what. Pre-S-M1 rows carry no actor and are reported as unattributed, never
    credited to whoever is running status now."""
    brain_dir = tmp_path / "brain"
    brain_dir.mkdir()
    meter = brain_dir.parent / "skill_reads.jsonl"
    meter.write_text(
        json.dumps({"skill": "r.md", "at": "2026-07-31T10:00:00", "actor": "alice"}) + "\n"
        + json.dumps({"skill": "r.md", "at": "2026-07-31T10:01:00", "actor": "bob"}) + "\n"
        + json.dumps({"skill": "r.md", "at": "2026-07-31T10:02:00", "actor": "alice"}) + "\n"
        + json.dumps({"skill": "r.md", "at": "2026-07-31T10:03:00"}) + "\n",
        encoding="utf-8",
    )
    with patch.object(container, "get_brain_dir", return_value=brain_dir):
        result = runner.invoke(app, ["status", "--json"])

    assert result.exit_code == 0, result.output
    ex = json.loads(result.output)["executions"]
    assert ex["total"] == 4
    assert ex["by_actor"] == {"alice": 2, "bob": 1, "unattributed": 1}
