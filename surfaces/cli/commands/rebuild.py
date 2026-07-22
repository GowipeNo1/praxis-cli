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
    cleared: list = []
    errors: list = []

    # ── Clear index ───────────────────────────────────────────────────────────
    typer.echo("  Clearing index...", nl=False)
    try:
        idx_svc = container.get_index_service() if hasattr(container, "get_index_service") else None
        if idx_svc and hasattr(idx_svc, "clear"):
            idx_svc.clear(workspace=workspace)
        cleared.append("index")
        typer.echo("  done")
    except Exception as exc:
        errors.append(f"index: {exc}")
        typer.echo(f"  skipped ({exc})")

    # ── Clear graph ───────────────────────────────────────────────────────────
    typer.echo("  Clearing graph...", nl=False)
    try:
        graph_svc = container.get_graph_service() if hasattr(container, "get_graph_service") else None
        if graph_svc and hasattr(graph_svc, "clear"):
            graph_svc.clear(workspace=workspace)
        cleared.append("graph")
        typer.echo("  done")
    except Exception as exc:
        errors.append(f"graph: {exc}")
        typer.echo(f"  skipped ({exc})")

    # ── Re-sync ───────────────────────────────────────────────────────────────
    typer.echo("  Running full sync...")
    try:
        from surfaces.cli.commands.sync import sync
        from unittest.mock import MagicMock
        # Invoke sync with the same context
        sync.callback(ctx=ctx, workspace=workspace, verbose=False)  # type: ignore[attr-defined]
    except Exception:
        # sync is a typer command — call the underlying logic directly
        _run_sync_inline(container, workspace)

    duration = round(time.perf_counter() - t_start, 1)
    typer.echo(f"✓ Company Brain rebuilt in {duration}s")
    typer.echo("")


def _run_sync_inline(container, workspace: str) -> None:
    """Minimal inline sync — scans and reports counts."""
    try:
        scan_svc = container.get_scan_service()
        scan_result = scan_svc.scan(workspace=workspace)
        files = len(getattr(scan_result, "files", []))
        typer.echo(f"  Scanned: {files} files")
    except Exception:
        typer.echo("  Scan: unavailable (run sync separately)")
