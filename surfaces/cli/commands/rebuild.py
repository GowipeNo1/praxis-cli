"""praxis rebuild — Force a full recompile of the Company Brain."""
from __future__ import annotations
import time

import typer

app = typer.Typer(name="rebuild", help="Force a full Company Brain recompile.")


@app.callback(invoke_without_command=True)
def rebuild(
    ctx: typer.Context,
    workspace: str = typer.Option("default", "--workspace", "-w"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """Force a full recompile of the Company Brain.

    Clears the existing knowledge index and graph, then runs the full
    sync pipeline from scratch. Use after major refactors or when the
    Company Brain appears stale.
    """
    if not yes:
        confirm = typer.confirm(
            "This will clear and recompile the Company Brain. Continue?",
            default=True,
        )
        if not confirm:
            typer.echo("Aborted.")
            raise typer.Exit(0)

    typer.echo("")
    typer.echo("Rebuilding Company Brain...")
    typer.echo("")

    container = ctx.obj
    t_start = time.perf_counter()

    # ── Clear index + graph — report each honestly, no fake "done" ────────────
    for label, getter in (("index", "get_index_service"), ("graph", "get_graph_service")):
        typer.echo(f"  Clearing {label}...", nl=False)
        svc = getattr(container, getter, lambda: None)()
        if svc is not None and hasattr(svc, "clear"):
            try:
                svc.clear(workspace=workspace)
                typer.echo(" done")
            except Exception as exc:
                typer.echo(f" failed ({exc})")
        else:
            typer.echo(" skipped (no store)")

    # ── Re-sync ───────────────────────────────────────────────────────────────
    # `sync` is the callback function itself (not a Click command wrapper), so call
    # it directly. Crucially, sync aborts loudly (typer.Exit) rather than sealing an
    # empty brain — so a no-op recompile never reaches the "✓ rebuilt" line below.
    typer.echo("  Running full sync...")
    from surfaces.cli.commands.sync import sync
    sync(ctx=ctx, workspace=workspace, verbose=False)

    duration = round(time.perf_counter() - t_start, 1)
    typer.echo(f"✓ Company Brain rebuilt in {duration}s")
    typer.echo("")
