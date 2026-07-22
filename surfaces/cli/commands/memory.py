"""CLI commands for the Praxis OS Memory Layer."""
from __future__ import annotations
import json
from typing import Optional

import typer

from surfaces.cli.core.errors import MemoryRuntimeError

app = typer.Typer(name="memory", help="Temporal memory — observe, query, and audit system history.")


def _get_runtime(ctx: typer.Context):
    """Resolve MemoryRuntime from DI container."""
    return ctx.obj.get_memory_runtime()


@app.command("list")
def list_records(
    ctx: typer.Context,
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Filter by source layer"),
    memory_type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by memory type"),
    limit: int = typer.Option(20, "--limit", "-n", help="Max records to return"),
    tag: Optional[str] = typer.Option(None, "--tag", help="Filter by tag"),
) -> None:
    """List temporal memory records with optional filters."""
    try:
        runtime = _get_runtime(ctx)
        result = runtime.query(
            source=source,
            memory_type=memory_type,
            tag=tag,
            limit=limit,
        )
        if not result.records:
            typer.echo("No memory records found.")
            return
        typer.echo(f"Found {result.total} record(s) in {result.duration_ms}ms:\n")
        for r in result.records:
            typer.echo(f"  [{r.memory_type}] {r.record_id[:8]}… | {r.source} | {r.timestamp[:19]}")
            if r.tags:
                typer.echo(f"    Tags: {', '.join(r.tags)}")
    except Exception as exc:
        raise MemoryRuntimeError(f"Memory list failed: {exc}") from exc


@app.command("timeline")
def timeline(
    ctx: typer.Context,
    source: str = typer.Argument(..., help="Source layer name (e.g. compiler, policy)"),
) -> None:
    """Show ordered temporal history for a single source layer."""
    try:
        runtime = _get_runtime(ctx)
        records = runtime.timeline(source)
        if not records:
            typer.echo(f"No memory records for source '{source}'.")
            return
        typer.echo(f"Timeline for '{source}' ({len(records)} record(s)):\n")
        for r in records:
            typer.echo(f"  {r.timestamp[:19]}  [{r.memory_type}]  {r.record_id[:8]}…")
    except Exception as exc:
        raise MemoryRuntimeError(f"Memory timeline failed: {exc}") from exc


@app.command("summary")
def summary(ctx: typer.Context) -> None:
    """Display aggregate statistics across all memory records."""
    try:
        runtime = _get_runtime(ctx)
        stats = runtime.summary()
        typer.echo(f"Total records : {stats['total_records']}")
        typer.echo(f"Workspace     : {stats['workspace']}")
        typer.echo("\nBy source:")
        for src, count in sorted(stats["sources"].items()):
            typer.echo(f"  {src:<20} {count}")
        typer.echo("\nBy type:")
        for mtype, count in sorted(stats["types"].items()):
            typer.echo(f"  {mtype:<20} {count}")
    except Exception as exc:
        raise MemoryRuntimeError(f"Memory summary failed: {exc}") from exc


@app.command("purge")
def purge(
    ctx: typer.Context,
    days: int = typer.Option(30, "--days", "-d", help="Remove records older than N days"),
) -> None:
    """Remove memory records older than N days."""
    try:
        runtime = _get_runtime(ctx)
        removed = runtime.purge(days)
        typer.echo(f"Purged {removed} record(s) older than {days} days.")
    except Exception as exc:
        raise MemoryRuntimeError(f"Memory purge failed: {exc}") from exc


@app.command("explain")
def explain(ctx: typer.Context) -> None:
    """Show metadata for the last memory operation."""
    try:
        runtime = _get_runtime(ctx)
        detail = runtime.explain()
        if not detail:
            typer.echo("No memory operation has been performed yet.")
            return
        typer.echo(json.dumps(detail, indent=2, default=str))
    except Exception as exc:
        raise MemoryRuntimeError(f"Memory explain failed: {exc}") from exc
