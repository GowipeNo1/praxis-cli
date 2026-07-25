"""explain must read the compiled brain — and stay readable on screen.

These used to depend on whatever brain happened to exist on the machine, so they failed
on any clean checkout. They now seed their own sealed brain (same pattern as
test_graph_commands.py) and assert real behaviour on both paths.
"""
from typer.testing import CliRunner

from surfaces.cli.app import app
from surfaces.cli.commands.explain import clean_evidence
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract

runner = CliRunner()


def _seed_brain(tmp_path, monkeypatch, claim_object="AuthService handles login"):
    brain = tmp_path / "brain"
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain))
    write_artifact(
        brain, workspace_id="ws", workspace_name="ws", repositories=[],
        entities=[EntityContract(id="e1", name="AuthService", kind="Class",
                                 repository="repo", document="src/auth.py",
                                 chunk="c1", evidence_id="ev1", metadata={})],
        claims=[ClaimContract(id="cl1", subject="repo", predicate="defines",
                              object=claim_object, confidence=0.9,
                              evidence="ev1", metadata={})],
        relationships=[],
    )


def test_explain_command(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch)
    result = runner.invoke(app, ["explain", "auth"])
    assert result.exit_code == 0
    assert "Praxis Brain Explanation" in result.output
    assert "AuthService" in result.output


def test_explain_without_brain_guides_the_next_step(tmp_path, monkeypatch):
    # Dead-ending a partner mid-demo is the failure this prevents: an empty brain must
    # name the commands that fix it, and must not point at a step that won't help.
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "does_not_exist"))
    result = runner.invoke(app, ["explain", "auth"])
    assert result.exit_code == 1
    assert "praxis init" in result.output and "praxis build" in result.output


def test_explain_strips_markdown_noise_from_evidence(tmp_path, monkeypatch):
    # Raw markdown leaking onto the terminal reads as broken output in a demo.
    _seed_brain(tmp_path, monkeypatch, claim_object="Telemetry is **never transmitted.**")
    result = runner.invoke(app, ["explain", "telemetry"])
    assert result.exit_code == 0
    assert "**" not in result.output


def test_clean_evidence_marks_excerpts_and_preserves_whole_sentences():
    # Prose excerpts end mid-sentence; say so rather than looking mangled.
    assert clean_evidence("It writes operational") == "It writes operational…"
    assert clean_evidence("A complete sentence.") == "A complete sentence."
    # A bare code identifier is the whole value — never imply it was truncated.
    assert clean_evidence("UpdateService") == "UpdateService"
    # Long text truncates on a word boundary, never mid-word.
    long_text = "word " * 60
    out = clean_evidence(long_text, limit=40)
    assert out.endswith("…") and len(out) <= 41 and "wor…" not in out
    # Markdown markers and collapsed whitespace.
    assert clean_evidence("**bold**  and\n`code`") == "bold and code…"
