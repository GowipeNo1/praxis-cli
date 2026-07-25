"""praxis graph — render the compiled Company Brain knowledge graph as ASCII.

No fabrication: nodes and edges come from the local brain artifact. An empty or
non-matching brain is reported plainly rather than invented.
"""
from __future__ import annotations

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Visualize the Company Brain knowledge graph (ASCII).")


@app.callback(invoke_without_command=True)
def graph(
    ctx: typer.Context,
    target: str = typer.Argument("", help="Topic to focus on (empty = all entities)."),
) -> None:
    """Render an ASCII knowledge graph from the compiled brain."""
    if ctx.invoked_subcommand is not None:
        return

    from surfaces.cli.core.errors import BrainError
    from surfaces.cli.runtime.brain.artifact import load_artifact

    console = container.context.console
    console.console.print(f"\n[bold]Praxis Knowledge Graph — '{target or 'all'}'[/bold]\n")

    try:
        brain = load_artifact(container.get_brain_dir(), verify=False)
    except BrainError:
        console.console.print("  No brain artifact yet. Run [bold]praxis sync[/bold] then [bold]praxis build[/bold].\n")
        raise typer.Exit(1)

    t = target.lower()
    entities = [e for e in brain.entities if not t or t in e.name.lower() or t in e.id.lower()]
    if not entities:
        console.console.print(
            f"  No entities match '{target}' "
            f"({brain.manifest.knowledge_nodes} in brain). Run [bold]praxis sync[/bold].\n"
        )
        return

    by_id = {e.id: e for e in brain.entities}
    for e in entities[:15]:
        console.console.print(f"  [bold cyan]{e.name}[/bold cyan] [{e.kind}]  [dim]{e.document}[/dim]")
        rels = [r for r in brain.relationships if r.source == e.id or r.target == e.id]
        for r in rels[:8]:
            other_id = r.target if r.source == e.id else r.source
            other = by_id.get(other_id)
            console.console.print(f"     └── [green]{r.type}[/green] → {other.name if other else other_id}")
        if not rels:
            console.console.print("     [dim](no relationships)[/dim]")
    console.console.print("")
    if len(entities) > 15:
        console.console.print("  [dim]…truncated. Narrow the target to see the rest.[/dim]\n")
