"""CLI command to render Praxis ASCII banner and onboarding checklist."""
from __future__ import annotations

import typer
from surfaces.cli.app import container

app = typer.Typer(help="Display the Praxis ASCII banner and status checklist.")


@app.callback(invoke_without_command=True)
def banner(ctx: typer.Context) -> None:
    """Show Praxis logo banner, version, and getting started checklist."""
    if ctx.invoked_subcommand is not None:
        return
    console = container.context.console
    console.print_banner()
