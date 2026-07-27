"""`praxis skills` must work bare.

Regression: the group had subcommands but no callback, so bare `praxis skills` exited
with "Missing command" — while the onboarding kit and README tell partners to type
exactly that. It now lists, and an empty store guides the next step instead of
dead-ending.
"""
import pathlib

from typer.testing import CliRunner

from surfaces.cli.app import app

runner = CliRunner()


def _isolate_store(tmp_path, monkeypatch):
    # skills_store() resolves off `~/.praxis` — it moved there so the CLI stops
    # writing into whatever cwd it was launched from. chdir alone therefore
    # isolates nothing: without repointing home these tests read and assert
    # against the developer's real skill store, passing or failing by accident.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)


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


def test_draft_help_advertises_no_hardcoded_third_party_repo():
    """Regression (#5): `skills draft --help` used to advertise a `data/cache/ruff`
    default and an `astral-sh/ruff` repo slug — a third-party repo leaking into a
    partner-facing surface."""
    result = runner.invoke(app, ["skills", "draft", "--help"])
    assert result.exit_code == 0, result.output
    assert "ruff" not in result.output.lower()
    assert "astral-sh" not in result.output


def test_bare_draft_uses_cwd_docs_not_a_missing_cache(tmp_path, monkeypatch):
    """Regression (#5): bare `praxis skills draft` pointed at a non-existent cache
    and told the user to 'run the connector fetch first' — a command that does not
    exist. It now drafts from the current directory's own docs."""
    _isolate_store(tmp_path, monkeypatch)
    (tmp_path / "CONTRIBUTING.md").write_text(
        "# Contributing\n\nAll changes must be reviewed by a named human before merge.\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["skills", "draft"])
    assert result.exit_code == 0, result.output
    assert "connector fetch" not in result.output
    assert "No cache" not in result.output


def test_flag_after_positional_argument_is_accepted():
    """Regression: `praxis ask "q" --live` failed with "Missing argument 'question'".

    Commands mount as Typer groups, and Click groups stop parsing at the first
    non-option, so a flag written AFTER the question was never seen — while the
    same flag BEFORE it worked. Users write it after. Groups that really have
    subcommands must keep the default, or they swallow the subcommand's flags
    (`config set-app --app-id …`), so both directions are pinned here.
    """
    from surfaces.cli.app import app as root_app

    # Callback-only command: flag after the positional argument must parse.
    result = runner.invoke(root_app, ["explain", "anything", "--help"])
    assert "Missing argument" not in result.output

    # Real group: the subcommand's own flags must still reach the subcommand.
    result = runner.invoke(root_app, ["config", "set-app", "--help"])
    assert result.exit_code == 0, result.output
    assert "No such option" not in result.output


def test_skills_store_is_home_based_not_cwd(tmp_path, monkeypatch):
    r"""Regression: skills_store() defaulted to Path.cwd()/.praxis/skills, which
    crashed when cwd was unwritable (C:\Windows\System32). It must live under
    ~/.praxis like the brain/config."""
    from surfaces.cli.commands.skills import skills_store
    from surfaces.cli.core.paths import get_praxis_dir
    monkeypatch.delenv("PRAXIS_SKILLS_DIR", raising=False)
    monkeypatch.chdir(tmp_path)                      # some other cwd
    assert skills_store() == get_praxis_dir() / "skills"
    assert "System32" not in str(skills_store())
