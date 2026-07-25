"""explain must read the compiled brain — and stay readable on screen.

These used to depend on whatever brain happened to exist on the machine, so they failed
on any clean checkout. They now seed their own sealed brain (same pattern as
test_graph_commands.py) and assert real behaviour on both paths.
"""
from typer.testing import CliRunner

from surfaces.cli.app import app
from surfaces.cli.commands.explain import render_evidence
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


def test_explain_renders_markdown_as_styling_not_raw(tmp_path, monkeypatch):
    # Markdown emphasis becomes terminal styling: the content survives, the raw `**`
    # markers do not (they used to be stripped and the altered text quoted — S-R7).
    _seed_brain(tmp_path, monkeypatch, claim_object="Telemetry is **never transmitted.**")
    result = runner.invoke(app, ["explain", "telemetry"])
    assert result.exit_code == 0
    assert "**" not in result.output
    assert "never transmitted" in result.output


def test_render_evidence_preserves_content_and_styles_emphasis():
    # Emphasis -> Rich styling tags; every content word preserved, nothing deleted.
    assert render_evidence("**bold**  and\n`code`") == "[bold]bold[/bold] and [cyan]code[/cyan]"
    # Whole short strings are shown as-is — no spurious mid-sentence ellipsis (the old
    # display-massaging that made single tokens look truncated is gone; use --verbatim
    # for exact bytes).
    assert render_evidence("A complete sentence.") == "A complete sentence."
    assert render_evidence("UpdateService") == "UpdateService"
    # A leading list marker and inline link are unwrapped as markdown structure.
    assert render_evidence("- see [the doc](http://x) now") == "see the doc now"
    # Markup-looking data is neutralized, never parsed as live console tags.
    assert render_evidence("[bold]hi[/bold]") == "\\[bold]hi\\[/bold]"
    # Long text truncates on a word boundary with a real ellipsis, never mid-word.
    out = render_evidence("word " * 60, limit=40)
    assert out.endswith("…") and "wor…" not in out
