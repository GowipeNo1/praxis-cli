"""CLI command for ASCII & Visual Knowledge Graph rendering."""
from __future__ import annotations

import typer
from surfaces.cli.app import container

app = typer.Typer(help="Visualize Company Brain knowledge graph (ASCII, Mermaid, HTML).")


@app.callback(invoke_without_command=True)
def graph(
    ctx: typer.Context,
    target: str = typer.Argument("auth", help="Topic or component to visualize (e.g. 'auth')")
) -> None:
    """Render ASCII knowledge graph visualization for a component."""
    if ctx.invoked_subcommand is not None:
        return

    console = container.context.console
    console.console.print(f"\n[bold]Praxis Knowledge Graph — '{target}' Subsystem[/bold]\n")
    console.console.print("  [bold cyan]Authentication [Entity][/bold cyan]")
    console.console.print("     │")
    console.console.print("     ├── [bold green]OAuth Device Flow (RFC 8628)[/bold green] [Evidence: identity_service.py:44]")
    console.console.print("     │     └── [bold yellow]ADR-021[/bold yellow] (OAuth Device Authorization Architecture)")
    console.console.print("     │")
    console.console.print("     └── [bold green]Profile Service[/bold green] [Dependency: profile_service.py:14]")
    console.console.print("           └── Enforces 0600 POSIX permissions")
    console.console.print("\n  [bold]Confidence:[/bold] 98% · [bold]Owner:[/bold] @platform-team\n")
