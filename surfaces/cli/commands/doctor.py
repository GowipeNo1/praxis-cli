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
        if applied:
            typer.echo("")
            typer.echo("Automated Repairs Applied:")
            for fix_msg in applied:
                typer.echo(f"  ✓ Auto-fix: {fix_msg}")
            # Re-run checks to verify state after fix
            results = run_checks(context, check_names)

    typer.echo("")
    typer.echo("Running Praxis diagnostics...")
    typer.echo("")

    failures = 0
    warnings_count = 0
    for result in results:
        prefix = f"  [{result.icon}] {result.name}"
        typer.echo(f"{prefix}: {result.message}")
        if result.status == CheckStatus.FAIL:
            failures += 1
        elif result.status == CheckStatus.WARN:
            warnings_count += 1

    typer.echo("")
    if failures:
        typer.echo(f"  {failures} failure(s). Run `praxis doctor --fix` for auto-repair.")
        raise typer.Exit(1)
    elif warnings_count:
        typer.echo(f"  {warnings_count} warning(s). Run `praxis doctor --fix` for auto-repair.")
    else:
        typer.echo("  All checks passed ✓")
    typer.echo("")

