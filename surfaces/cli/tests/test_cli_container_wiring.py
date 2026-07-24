"""Regression test: the CLI container must be reachable via ctx.obj.

11 commands (login, logout, whoami, status, sync, ask, rebuild, doctor, ...)
read `ctx.obj` to get the container. The root callback in app.py must set it,
or every one of those commands crashes with AttributeError on first use. This
was broken and undetected because unit tests exercise services directly, not
CLI invocation — so this test drives the actual CLI via CliRunner.
"""
from typer.testing import CliRunner

runner = CliRunner()


def test_whoami_via_cli_has_container(monkeypatch, tmp_path):
    # Isolate the profile dir so we don't touch the real ~/.praxis.
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from surfaces.cli.app import app

    # whoami with no identity should exit cleanly with a "not logged in"
    # message — NOT crash with AttributeError from a None container.
    result = runner.invoke(app, ["whoami"])
    assert "AttributeError" not in (result.output or "")
    if result.exception is not None:
        assert not isinstance(result.exception, AttributeError)


def test_root_callback_sets_ctx_obj():
    import typer

    from surfaces.cli.app import container, main_callback

    class FakeCtx:
        obj = None
        invoked_subcommand = "something"

    ctx = FakeCtx()
    main_callback(ctx)  # type: ignore[arg-type]
    assert ctx.obj is container


def test_export_service_writes_where_brain_dir_reads(monkeypatch, tmp_path):
    """The brain-export writer and every reader (status/inspect/push/pull) must use
    the SAME dir. Previously the writer used a per-workspace path the readers never
    looked at, so a build then a push silently disagreed."""
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from surfaces.cli.app import container

    assert container.get_brain_export_service()._brain_dir == container.get_brain_dir()
