"""praxis doctor — Diagnose and fix Company Brain issues.

Runs a set of deterministic health checks and prints results with
actionable fix suggestions.
"""
from __future__ import annotations
import sys
from typing import Optional

import typer

from surfaces.cli.runtime.diagnostics.checks import run_checks, CheckStatus

app = typer.Typer(name="doctor", help="Diagnose and fix Company Brain issues.")


@app.callback(invoke_without_command=True)
def doctor(
    ctx: typer.Context,
    check: Optional[str] = typer.Option(
        None, "--check", "-c",
        help="Specific check to run: init | sync | connectors | memory | config | python | all",
    ),
    fix: bool = typer.Option(
        False, "--fix", help="Print fix hints for any warnings or failures"
    ),
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Run diagnostics and report Company Brain health.

    Examples:
      praxis doctor
      praxis doctor --check connectors
      praxis doctor --fix
      praxis doctor --json
    """
    import json as _json

    container = ctx.obj
    context = getattr(container, "context", container)

    # Determine which checks to run
    check_map = {
        "init":       "init",
        "sync":       "init",     # sync check is covered by init check
        "connectors": "connectors",
        "memory":     "memory",
        "config":     "config",
        "python":     "python",
    }
    if check and check != "all":
        mapped = check_map.get(check, check)
        check_names = [mapped]
    else:
        check_names = None   # all

    results = run_checks(context, check_names)

    if json_out:
        typer.echo(_json.dumps([r.to_dict() for r in results], indent=2))
        return

    from surfaces.cli.runtime.diagnostics.checks import run_autofix

    if fix:
        applied = run_autofix(context, results)
        typer.echo("")
        if applied:
            typer.echo("Automated Repairs Applied:")
            for fix_msg in applied:
                typer.echo(f"  ✓ Auto-fix: {fix_msg}")
            # Re-run checks to verify state after fix
            results = run_checks(context, check_names)
        else:
            # Silence here read as "--fix did nothing"; the remaining items are ones
            # only a human can resolve, so say that and show each one's guidance below.
            typer.echo("No automated repair available for the remaining items.")

    typer.echo("")
    typer.echo("Running Praxis diagnostics...")
    typer.echo("")

    failures = 0
    warnings_count = 0
    for result in results:
        prefix = f"  [{result.icon}] {result.name}"
        typer.echo(f"{prefix}: {result.message}")
        # Surface the per-check remediation — the flag promised a repair, so a check it
        # can't auto-repair must at least say how to fix it by hand.
        if result.status in (CheckStatus.FAIL, CheckStatus.WARN) and getattr(result, "fix", None):
            typer.echo(f"        → {result.fix}")
        if result.status == CheckStatus.FAIL:
            failures += 1
        elif result.status == CheckStatus.WARN:
            warnings_count += 1

    # Don't tell people to run the flag they just ran — that was a loop.
    hint = "" if fix else " Run `praxis doctor --fix` for auto-repair."
    typer.echo("")
    if failures:
        typer.echo(f"  {failures} failure(s).{hint}")
        raise typer.Exit(1)
    elif warnings_count:
        typer.echo(f"  {warnings_count} warning(s).{hint}")
    else:
        typer.echo("  All checks passed ✓")
    typer.echo("")

