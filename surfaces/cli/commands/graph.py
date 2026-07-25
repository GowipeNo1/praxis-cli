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
        console.console.print(
            "  No brain artifact yet — nothing has been compiled.\n\n"
            "  [bold]Next:[/bold]\n"
            "    praxis init           [dim]# register this repo (once per project)[/dim]\n"
            "    praxis build          [dim]# compile it into your Company Brain[/dim]\n"
            "    praxis graph <topic>  [dim]# then ask again[/dim]\n"
        )
        raise typer.Exit(1)

    t = target.lower()
    entities = [e for e in brain.entities if not t or t in e.name.lower() or t in e.id.lower()]
    if not entities:
        console.console.print(
            f"  No entities match '{target}' "
            f"({brain.manifest.knowledge_nodes} in brain).\n\n"
            f"  Try another topic, or compile more with [bold]praxis build[/bold] "
            f"([bold]--code .[/bold] to include this repo's source).\n"
        )
        return

    # Brain-derived text (names, kinds, paths) is escaped before reaching Rich: a
    # bracketed filename like `docs/[draft] spec.md` is ordinary in real repos and
    # would otherwise be parsed as console markup (or crash with MarkupError).
    from rich.markup import escape

    by_id = {e.id: e for e in brain.entities}
    for e in entities[:15]:
        console.console.print(
            f"  [bold cyan]{escape(e.name)}[/bold cyan] "
            f"{escape(f'[{e.kind}]')}  [dim]{escape(str(e.document))}[/dim]"
        )
        rels = [r for r in brain.relationships if r.source == e.id or r.target == e.id]
        for r in rels[:8]:
            other_id = r.target if r.source == e.id else r.source
            other = by_id.get(other_id)
            name = other.name if other else other_id
            console.console.print(f"     └── [green]{escape(r.type)}[/green] → {escape(name)}")
        if not rels:
            console.console.print("     [dim](no relationships)[/dim]")
    console.console.print("")
    if len(entities) > 15:
        console.console.print("  [dim]…truncated. Narrow the target to see the rest.[/dim]\n")
    # No edges has two different causes; saying the wrong one sends the user in circles.
    # If the brain already holds code entities, source WAS compiled and there simply were
    # no inheritance edges — recompiling would not help (and `build` REPLACES the brain
    # rather than merging, so a bare `--code` would drop the docs claims).
    if not brain.relationships:
        has_code = any(e.kind in {"Class", "Function"} for e in brain.entities)
        if has_code:
            console.console.print(
                "  [dim]No architecture edges — this brain's source has no class "
                "inheritance to graph.[/dim]\n"
            )
        else:
            console.console.print(
                "  [dim]No architecture edges — this brain was built from docs only, and "
                "edges come from source.[/dim]\n"
                "  Compile both together (build replaces the brain, so pass both): "
                "[bold]praxis build --docs . --code .[/bold]\n"
            )
