"""`praxis ask` must never dress a dry-run stub up as a real answer.

Regression: the default (no --live) path called no model, yet printed the stub as prose
with "Confidence : 0.75 (MEDIUM)" — a hardcoded number from confidence.py rendered as a
measurement — while the "[DRY RUN …]" banner was stripped and only the LIVE case was
labelled. A partner's first question got a confident-looking non-answer.

ADR-0010 (S-R8) removed the stub from the default path entirely — `ask` now answers
from the compiled brain, and the connector is reached only with `--live`. These tests
therefore drive the connector path explicitly. They still guard the renderer: *if* a
dry-run response ever reaches it, it must be labelled and must report no confidence.
That the default is no longer a stub at all is asserted in test_ask_from_brain.py.
"""
from unittest.mock import MagicMock

from typer.testing import CliRunner

from surfaces.cli.commands.ask import app as ask_app
from surfaces.cli.runtime.response.contracts.ai_response import AIResponse, ResponseClass

runner = CliRunner()


def _container(dry_run=True):
    resp = AIResponse(
        raw_text="[DRY RUN — Local/llama3] I would send this prompt to the local model.",
        answer="I would send this prompt to the local model.",
        confidence=0.0 if dry_run else 0.83,
        connector_id="local",
        model="llama3",
        question="q",
        duration_ms=4,
        dry_run=dry_run,
        classification=ResponseClass.INFORMATIONAL,
    )
    c = MagicMock()
    c.get_response_runtime.return_value.process.return_value = resp
    c.context.console = MagicMock()
    return c


def test_dry_run_is_labelled_and_reports_no_confidence():
    result = runner.invoke(ask_app, ["what must services use", "--live"], obj=_container(dry_run=True))
    assert result.exit_code == 0, result.output
    assert "DRY RUN" in result.output, "an unlabelled stub reads as a real answer"
    assert "n/a (dry run)" in result.output
    # The fabricated mid-range score must never be rendered as a measurement.
    assert "0.75" not in result.output
    assert "(MEDIUM)" not in result.output


def test_dry_run_tells_the_user_how_to_get_a_real_answer():
    result = runner.invoke(ask_app, ["q", "--live"], obj=_container(dry_run=True))
    assert "--live" in result.output


def test_live_answer_still_reports_its_confidence():
    result = runner.invoke(ask_app, ["q", "--live"], obj=_container(dry_run=False))
    assert "0.83" in result.output
    assert "DRY RUN" not in result.output
