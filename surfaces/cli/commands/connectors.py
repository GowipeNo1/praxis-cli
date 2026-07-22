"""CLI commands for the Praxis OS Connector Runtime."""
from __future__ import annotations
import json

import typer

from surfaces.cli.core.errors import ConnectorRuntimeError

app = typer.Typer(
    name="connectors",
    help="AI connector dispatch — query models via assembled context.",
)


def _get_runtime(ctx: typer.Context):
    return ctx.obj.get_connector_runtime()


@app.command("list")
def list_connectors(ctx: typer.Context) -> None:
    """List all registered connectors and their models."""
    try:
        runtime = _get_runtime(ctx)
        ids = runtime.list_connectors()
        if not ids:
            typer.echo("No connectors registered.")
            return
        typer.echo(f"Registered connectors ({len(ids)}):")
        for cid in ids:
            typer.echo(f"  - {cid}")
    except Exception as exc:
        raise ConnectorRuntimeError(f"List failed: {exc}") from exc


@app.command("query")
def query(
    ctx: typer.Context,
    question: str = typer.Argument(..., help="Question to ask the AI model"),
    connector: str = typer.Option("local", "--connector", "-c", help="Connector ID to use"),
    workspace: str = typer.Option("default", "--workspace", "-w"),
    repository: str = typer.Option("", "--repo", "-r"),
    live: bool = typer.Option(False, "--live", help="Disable dry_run (requires API key)"),
) -> None:
    """Dispatch a question through the full connector pipeline (dry-run by default)."""
    try:
        from surfaces.cli.runtime.connector.contracts.connector_request import ConnectorRequest
        runtime = _get_runtime(ctx)
        request = ConnectorRequest(
            question=question,
            workspace=workspace,
            repository=repository,
            connector_id=connector,
            dry_run=not live,
        )
        result = runtime.query(request)
        mode = "" if result.dry_run else " [LIVE]"
        typer.echo(f"Connector : {result.connector_id} ({result.model}){mode}")
        typer.echo(f"Duration  : {result.duration_ms}ms")
        typer.echo(f"Question  : {result.question}")
        typer.echo(f"\nAnswer:")
        typer.echo(result.answer)
    except Exception as exc:
        raise ConnectorRuntimeError(f"Query failed: {exc}") from exc


@app.command("summary")
def summary(ctx: typer.Context) -> None:
    """Display aggregate connector query statistics for this session."""
    try:
        runtime = _get_runtime(ctx)
        stats = runtime.summary()
        typer.echo(f"Total queries  : {stats['total_queries']}")
        typer.echo(f"Total duration : {stats['total_duration_ms']}ms")
        typer.echo(f"Avg duration   : {stats['avg_duration_ms']}ms")
        if stats["per_connector"]:
            typer.echo("Per connector  :")
            for cid, count in sorted(stats["per_connector"].items()):
                typer.echo(f"  {cid}: {count}")
        typer.echo(f"Registered     : {', '.join(stats['registered_connectors'])}")
    except Exception as exc:
        raise ConnectorRuntimeError(f"Summary failed: {exc}") from exc


@app.command("explain")
def explain(ctx: typer.Context) -> None:
    """Show full metadata for the last connector operation."""
    try:
        runtime = _get_runtime(ctx)
        detail = runtime.explain()
        if not detail:
            typer.echo("No connector query has been performed yet.")
            return
        typer.echo(json.dumps(detail, indent=2, default=str))
    except Exception as exc:
        raise ConnectorRuntimeError(f"Explain failed: {exc}") from exc
