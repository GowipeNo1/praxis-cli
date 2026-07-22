"""Regression test: internal pipeline commands must stay off the top-level
surface (ADR-047/048) — they belong under `praxis debug` only.

Without this, every module in commands/ gets mounted twice (top-level AND
under debug), cluttering the primary product interface with 14 internal
plumbing commands (chunk/compile/scan/document/...) a design partner never
needs to see.
"""
import typer

from surfaces.cli.core.registry import _internal_only_modules, load_commands


def test_internal_only_modules_matches_debug_registrations():
    from surfaces.cli.commands.debug import _INTERNAL_MODULES
    internal = _internal_only_modules()
    assert internal  # sanity: the set isn't empty
    assert "compile" in internal
    assert "chunk" in internal
    assert "scan" in internal
    # every debug-mounted module's stem must be in the exclusion set
    for path in _INTERNAL_MODULES.values():
        assert path.rsplit(".", 1)[-1] in internal


def test_internal_commands_excluded_from_top_level():
    app = typer.Typer()
    load_commands(app)
    top_level_names = {g.name for g in app.registered_groups}
    internal = _internal_only_modules()
    assert not (top_level_names & internal), (
        f"Internal-only commands leaked to top level: {top_level_names & internal}"
    )


def test_product_commands_still_present_at_top_level():
    app = typer.Typer()
    load_commands(app)
    top_level_names = {g.name for g in app.registered_groups}
    for expected in ("build", "push", "pull", "connect", "mcp", "login", "status", "doctor", "debug"):
        assert expected in top_level_names, f"Expected product command '{expected}' missing from top level"
