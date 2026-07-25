"""`praxis skills` must work bare.

Regression: the group had subcommands but no callback, so bare `praxis skills` exited
with "Missing command" — while the onboarding kit and README tell partners to type
exactly that. It now lists, and an empty store guides the next step instead of
dead-ending.
"""
from typer.testing import CliRunner

from surfaces.cli.app import app

runner = CliRunner()


def _isolate_store(tmp_path, monkeypatch):
    # skills_store() resolves off the cwd's .praxis dir; run from a scratch dir so the
    # test never reads or writes the developer's real skill store.
    monkeypatch.chdir(tmp_path)


def test_bare_skills_lists_instead_of_erroring(tmp_path, monkeypatch):
    _isolate_store(tmp_path, monkeypatch)
    result = runner.invoke(app, ["skills"])
    assert result.exit_code == 0, result.output
    assert "Missing command" not in result.output
    assert "drafts" in result.output and "certified" in result.output


def test_empty_skills_store_guides_next_step(tmp_path, monkeypatch):
    _isolate_store(tmp_path, monkeypatch)
    result = runner.invoke(app, ["skills"])
    assert result.exit_code == 0
    assert "praxis skills draft" in result.output
    assert "praxis skills approve" in result.output


def test_skills_list_subcommand_still_works(tmp_path, monkeypatch):
    # The explicit form must keep working — docs and muscle memory both use it.
    _isolate_store(tmp_path, monkeypatch)
    result = runner.invoke(app, ["skills", "list"])
    assert result.exit_code == 0
    assert "drafts" in result.output
