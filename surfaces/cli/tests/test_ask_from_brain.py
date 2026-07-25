"""S-R8 gate: `praxis ask` answers from the compiled brain, no model required (ADR-0010).

Before this, `ask` dispatched every question to the connector runtime: without
`--live` it printed a dry-run stub that called no model, with `--live` it needed
Ollama or an API key — and the bare-`praxis` REPL routes *every* non-command line
into `ask`, so a partner's first question hit a non-answer while the brain full of
cited claims sat unread on disk.

The gate, verbatim from docs/SPRINTS.md S-R8:
  with **no model installed**, `ask` about a topic in the brain returns cited
  claims with working permalinks; about an absent topic it says so and cites
  nothing; **zero network calls asserted by test**; `--live` still reaches the
  connector.
"""
import json
import re
import socket
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from surfaces.cli.commands.ask import app as ask_app
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.brain.mcp_server import BrainMCPServer
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract

runner = CliRunner()

# The rule text lives in a real file so the permalink can be resolved back to it.
DOC = """# Service handbook

Every service must use the shared auth client for token exchange.

Deployments are announced in #releases before they start.
"""
RULE = "Every service must use the shared auth client for token exchange."


@pytest.fixture
def brain_dir(tmp_path) -> Path:
    """A compiled brain whose claims carry real `<relpath>#L..` permalinks."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "docs").mkdir()
    (repo / "docs" / "handbook.md").write_text(DOC, encoding="utf-8")

    claims = [
        ClaimContract(
            id="cl1", subject="handbook.md", predicate="requires", object=RULE,
            confidence=0.9, evidence="ev1",
            metadata={"evidence_url": "docs/handbook.md#L3-L3", "human_readable": RULE},
        ),
        ClaimContract(
            id="cl2", subject="handbook.md", predicate="has_convention",
            object="Deployments are announced in #releases before they start.",
            confidence=0.8, evidence="ev2",
            metadata={"evidence_url": "docs/handbook.md#L5-L5",
                      "human_readable": "Deployments are announced in #releases."},
        ),
        # A second "must" claim, so the deontic word is ubiquitous in this corpus —
        # exactly the shape of a real governance brain.
        ClaimContract(
            id="cl3", subject="handbook.md", predicate="requires",
            object="All database migrations must be reviewed by a second engineer before merge.",
            confidence=0.85, evidence="ev3",
            metadata={"evidence_url": "docs/handbook.md#L7-L7",
                      "human_readable": "Migrations must be reviewed by a second engineer."},
        ),
    ]
    entities = [EntityContract(id="e1", name="handbook.md", kind="Document", repository="repo",
                               document="docs/handbook.md", chunk="c1", evidence_id="ev1", metadata={})]
    out = tmp_path / "brain"
    write_artifact(out, workspace_id="ws", workspace_name="WS", repositories=[],
                   entities=entities, claims=claims, relationships=[])
    return out


def _container(brain_dir: Path) -> MagicMock:
    c = MagicMock()
    c.get_brain_dir.return_value = brain_dir
    c.context.console = MagicMock()
    return c


# ── the brain answers, with no model installed ───────────────────────────────

def test_ask_returns_cited_claims_with_no_model(brain_dir):
    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["what must services use for auth"], obj=c)

    assert result.exit_code == 0, result.output
    assert RULE in result.output, "the claim's verbatim object is the answer"
    assert "docs/handbook.md#L3-L3" in result.output, "a claim without its permalink is not a citation"
    assert "DRY RUN" not in result.output, "the default path is a real answer, not a stub"


def test_default_path_never_calls_the_connector(brain_dir):
    """No model, no connector runtime — the whole point of ADR-0010."""
    c = _container(brain_dir)
    runner.invoke(ask_app, ["what must services use for auth"], obj=c)
    c.get_response_runtime.assert_not_called()


def test_printed_permalink_resolves_to_the_quoted_text(brain_dir):
    """'Working permalink' = the line range really contains the quoted words."""
    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["auth client token exchange"], obj=c)

    m = re.search(r"(\S+\.md)#L(\d+)-L(\d+)", result.output)
    assert m, f"no permalink in output: {result.output}"
    relpath, start, end = m.group(1), int(m.group(2)), int(m.group(3))

    source = (brain_dir.parent / "repo" / relpath).read_text(encoding="utf-8").splitlines()
    span = "\n".join(source[start - 1:end])
    assert RULE in span, f"permalink {m.group(0)} does not resolve to the quoted text"


# ── an absent topic refuses, and cites nothing ───────────────────────────────

def test_absent_topic_says_so_and_cites_nothing(brain_dir):
    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["what is the kubernetes ingress policy"], obj=c)

    assert "#L" not in result.output, "refusal must cite nothing"
    assert RULE not in result.output
    assert "no" in result.output.lower(), "the refusal must say so plainly"


def test_refusal_names_a_command_that_exists(brain_dir):
    """S-R6's no-dead-ends rule: every terminal state names a real next step."""
    from surfaces.cli.app import app as root_app

    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["what is the kubernetes ingress policy"], obj=c)

    named = set(re.findall(r"praxis (\w+)", result.output))
    assert named, "a refusal with no next step is a dead end"
    # Click's resolved dispatch table — exactly what the user's shell would hit.
    import typer.main
    real = set(typer.main.get_command(root_app).commands)
    assert named <= real, f"refusal names commands that do not exist: {named - real}"


def test_function_words_alone_do_not_manufacture_a_match(brain_dir):
    """A question sharing only 'what/is/the/for' with the brain is not an answer."""
    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["what is the procedure for the thing"], obj=c)
    assert RULE not in result.output


def test_ubiquitous_deontic_word_alone_does_not_manufacture_a_match(brain_dir):
    """Caught live, not by fixture: asking about auth returned a *migrations* claim,
    matched only on 'must'. A hardcoded stopword list cannot fix this — 'must' is
    the single most load-bearing word in a governance corpus and must stay
    searchable where it is rare. The corpus decides: a term carried by most claims
    distinguishes none of them.
    """
    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["what must the kubernetes ingress do"], obj=c)
    assert "#L" not in result.output, "matched on a word every claim contains"
    assert "migrations" not in result.output


def test_a_rare_deontic_word_still_searches(brain_dir):
    """The converse: 'must' stays a real search term where it is not ubiquitous —
    the fix must be corpus-derived, not a bigger banned-word list.
    """
    from surfaces.cli.runtime.brain.artifact import load_artifact

    brain = load_artifact(brain_dir, verify=False)
    # Only one of these three claims carries "reviewed".
    hits = BrainMCPServer(brain).call_tool("search", {"query": "reviewed"})["results"]
    assert len(hits) == 1
    assert "migrations" in hits[0]["object"]


def test_no_brain_at_all_names_the_build_command(tmp_path):
    c = _container(tmp_path / "nothing-here")
    result = runner.invoke(ask_app, ["anything"], obj=c)
    assert result.exit_code != 0
    assert "praxis build" in result.output


# ── zero network, asserted by test rather than by intent ─────────────────────

def test_zero_network_calls(brain_dir, monkeypatch):
    def _boom(*a, **kw):
        raise AssertionError("ask opened a socket — the default path must be offline")

    monkeypatch.setattr(socket, "socket", _boom)
    monkeypatch.setattr(socket, "create_connection", _boom)

    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["what must services use for auth"], obj=c)
    assert result.exit_code == 0, result.output
    assert RULE in result.output


# ── --live still reaches the connector ───────────────────────────────────────

def test_live_still_reaches_the_connector(brain_dir):
    from surfaces.cli.runtime.response.contracts.ai_response import AIResponse, ResponseClass

    c = _container(brain_dir)
    c.get_response_runtime.return_value.process.return_value = AIResponse(
        raw_text="x", answer="a live model said this", confidence=0.83,
        connector_id="local", model="llama3", question="q", duration_ms=4,
        dry_run=False, classification=ResponseClass.INFORMATIONAL,
    )
    result = runner.invoke(ask_app, ["what must services use", "--live"], obj=c)

    assert result.exit_code == 0, result.output
    c.get_response_runtime.assert_called()
    assert "a live model said this" in result.output


# ── machine-readable surface stays honest ────────────────────────────────────

def test_raw_emits_the_claims_and_their_permalinks(brain_dir):
    c = _container(brain_dir)
    result = runner.invoke(ask_app, ["auth client", "--raw"], obj=c)

    payload = json.loads(result.output)
    assert payload["claims"], "raw output must carry the claims"
    assert payload["claims"][0]["evidence_url"] == "docs/handbook.md#L3-L3"
    assert payload["claims"][0]["object"] == RULE


# ── one mechanism, two surfaces: MCP agents get the permalink too ────────────

def test_mcp_search_view_carries_the_permalink(brain_dir):
    """An agent over MCP received claims with no evidence_url — an uncited citation."""
    from surfaces.cli.runtime.brain.artifact import load_artifact

    server = BrainMCPServer(load_artifact(brain_dir, verify=False))
    results = server.call_tool("search", {"query": "auth client"})["results"]
    assert results
    assert results[0]["evidence_url"] == "docs/handbook.md#L3-L3"


def test_mcp_search_drops_function_words(brain_dir):
    """Same ranking rule as the CLI — an absent topic must return nothing."""
    from surfaces.cli.runtime.brain.artifact import load_artifact

    server = BrainMCPServer(load_artifact(brain_dir, verify=False))
    assert server.call_tool("search", {"query": "what is the kubernetes ingress policy"})["results"] == []
