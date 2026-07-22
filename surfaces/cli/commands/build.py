"""praxis build — Compile the workspace's Company Brain artifact.

Combines already-compiled knowledge (`praxis compile build`) with git-history
claims (`praxis history scan`, best-effort) and renders skills, then writes
the deterministic brain artifact to the workspace's brain/ directory.
"""
from __future__ import annotations

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Compile the Company Brain artifact.")


@app.callback(invoke_without_command=True)
def build(ctx: typer.Context) -> None:
    """Build the Company Brain artifact from compiled knowledge + git history."""
    if ctx.invoked_subcommand is not None:
        return
    console = container.context.console
    service = container.get_brain_export_service()

    console.console.print("\n[bold]Building Company Brain...[/bold]\n")
    report = service.build()
    m = report.manifest

    if not report.repositories_compiled:
        console.warning(
            "No repositories were compiled. Run `praxis sync` first."
        )

    console.success(
        f"Brain built — {m.knowledge_nodes} entities · {m.claims} claims"
    )
    console.console.print(f"  [bold]Repositories:[/bold]  {', '.join(report.repositories_compiled) or 'none'}")
    if report.repositories_skipped:
        console.console.print(
            f"  [dim]Skipped (not compiled):[/dim] {', '.join(report.repositories_skipped)}"
        )
    if report.repositories_with_history:
        console.console.print(
            f"  [bold]History-enriched:[/bold] {', '.join(report.repositories_with_history)}"
        )
    else:
        console.console.print(
            "  [dim]No git-history claims (run `praxis history scan <repo>`).[/dim]"
        )
    console.console.print(f"  [bold]Brain hash:[/bold]    {m.brain_hash[:16]}...")
    console.console.print(f"\n  Next: praxis push\n")
