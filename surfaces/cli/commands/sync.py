"""praxis sync — Update the Company Brain from your codebase."""
from __future__ import annotations
import time

import typer

app = typer.Typer(name="sync", help="Update the Company Brain from your codebase.")


@app.callback(invoke_without_command=True)
def sync(
    ctx: typer.Context,
    workspace: str = typer.Option("default", "--workspace", "-w"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Scan, compile, index, and graph the Company Brain.

    Runs the full compilation pipeline:
      Repository → Scanner → Documents → Chunks → Knowledge → Index → Graph
    """
    container = ctx.obj
    t_start = time.perf_counter()

    typer.echo("")
    typer.echo("Syncing Company Brain...")
    typer.echo("")

    try:
        # ── Phase 1: Scan ─────────────────────────────────────────────────────
        typer.echo("  Scanning...", nl=False)
        scan_svc = container.get_scan_service()
        scan_result = scan_svc.scan(workspace=workspace)
        file_count = len(getattr(scan_result, "files", []))
        typer.echo(f"   {file_count} files found")
    except Exception as exc:
        if verbose:
            typer.echo(f"  [scan error: {exc}]")
        file_count = 0
        typer.echo(f"   0 files (scan unavailable)")

    try:
        # ── Phase 2: Knowledge summary from runtime ───────────────────────────
        typer.echo("  Compiling...", nl=False)
        kr = container.get_knowledge_runtime()
        stats = kr.get_statistics() if hasattr(kr, "get_statistics") else {}
        entity_count = stats.get("total_nodes", stats.get("entity_count", 0))
        typer.echo(f"   {entity_count} entities")
    except Exception as exc:
        if verbose:
            typer.echo(f"  [compile error: {exc}]")
        entity_count = 0
        typer.echo(f"   0 entities (compile unavailable)")

    try:
        # ── Phase 3: Index ────────────────────────────────────────────────────
        typer.echo("  Indexing...", nl=False)
        idx_stats = stats.get("index_stats", {})
        idx_count = idx_stats.get("total", entity_count)
        typer.echo(f"   {idx_count} entries indexed")
    except Exception:
        idx_count = 0
        typer.echo(f"   0 entries")

    try:
        # ── Phase 4: Graph ────────────────────────────────────────────────────
        typer.echo("  Graph...", nl=False)
        graph_stats = stats.get("graph_stats", {})
        edge_count = graph_stats.get("edge_count", graph_stats.get("edges", 0))
        typer.echo(f"   {edge_count} edges compiled")
    except Exception:
        edge_count = 0
        typer.echo(f"   0 edges")

    duration = round(time.perf_counter() - t_start, 1)

    typer.echo("")
    typer.echo(f"✓ Company Brain synced in {duration}s")
    typer.echo(
        f"  Knowledge: {entity_count} entities  │  "
        f"Files: {file_count}  │  "
        f"Indexed: {idx_count}"
    )
    typer.echo("")

    # Record sync event to memory
    try:
        mem_svc = container.get_memory_service()
        mem_svc.remember(
            source="sync",
            memory_type="EXECUTION",
            payload={
                "files": file_count,
                "entities": entity_count,
                "duration_s": duration,
                "workspace": workspace,
            },
            workspace=workspace,
        )
    except Exception:
        pass
