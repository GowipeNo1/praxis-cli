"""explain/graph must surface REAL brain data (or say there's none) — never fabricate.

Regression: both commands used to print hardcoded fiction ("Authentication Subsystem",
"OAuth Device Flow", fake evidence permalinks, "98%") for any input, on an empty brain.
"""
from typer.testing import CliRunner

from surfaces.cli.app import app
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract

runner = CliRunner()

# Strings the old stubs invented — none may ever appear again.
_FABRICATED = ("Authentication Subsystem", "OAuth Device Flow", "@platform-team",
               "0600 POSIX", "ADR-021", "RFC 8628", "98%")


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


def _assert_no_fabrication(output):
    for fake in _FABRICATED:
        assert fake not in output, f"fabricated string leaked: {fake!r}"


def test_graph_shows_real_entities(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch)
    result = runner.invoke(app, ["graph", "auth"])
    assert result.exit_code == 0
    assert "Praxis Knowledge Graph" in result.output and "AuthService" in result.output
    _assert_no_fabrication(result.output)


def test_explain_shows_real_claims(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch)
    result = runner.invoke(app, ["explain", "auth"])
    assert result.exit_code == 0
    assert "AuthService" in result.output and "defines" in result.output
    _assert_no_fabrication(result.output)


def test_explain_no_evidence_is_honest(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch)
    result = runner.invoke(app, ["explain", "nonexistent_zzz_topic"])
    assert result.exit_code == 0
    assert "No evidence" in result.output
    _assert_no_fabrication(result.output)


def test_no_brain_is_honest(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "does_not_exist"))
    result = runner.invoke(app, ["explain", "auth"])
    assert result.exit_code == 1
    assert "No brain artifact" in result.output
    _assert_no_fabrication(result.output)
