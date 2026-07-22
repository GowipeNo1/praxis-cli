"""CLI commands for the Praxis OS Response Runtime."""
from __future__ import annotations
import json

import typer

from surfaces.cli.core.errors import ResponseRuntimeError

app = typer.Typer(
    name="response",
    help="Full OS pipeline — context → AI → normalized response.",
)


def _get_runtime(ctx: typer.Context):
    return ctx.obj.get_response_runtime()


@app.command("ask")
def ask(
    ctx: typer.Context,
    question: str = typer.Argument(..., help="Question to ask through the full pipeline"),
    connector: str = typer.Option("local", "--connector", "-c", help="Connector ID"),
    workspace: str = typer.Option("default", "--workspace", "-w"),
    repository: str = typer.Option("", "--repo", "-r"),
    live: bool = typer.Option(False, "--live", help="Disable dry_run (requires API key)"),
    no_routing: bool = typer.Option(False, "--no-routing", help="Skip OS action routing"),
    threshold: float = typer.Option(0.5, "--threshold", "-t", help="Confidence threshold"),
) -> None:
    """Ask a question through the full OS pipeline: context → AI → normalized response."""
    try:
        from surfaces.cli.runtime.response.contracts.response_query import ResponseQuery
        runtime = _get_runtime(ctx)
        query = ResponseQuery(
            question=question,
            connector_id=connector,
            workspace=workspace,
            repository=repository,
            dry_run=not live,
            confidence_threshold=threshold,
            enable_routing=not no_routing,
        )
        response = runtime.process(query)
        mode = "" if response.dry_run else " [LIVE]"
        typer.echo(f"Connector      : {response.connector_id} ({response.model}){mode}")
        typer.echo(f"Classification : {response.classification.value}")
        typer.echo(f"Confidence     : {response.confidence:.2f}")
        typer.echo(f"Duration       : {response.duration_ms}ms")
        typer.echo(f"Citations      : {len(response.citations)}")
        typer.echo(f"Actions        : {[a.action_type for a in response.actions]}")
        typer.echo(f"Routed to      : {response.routed_to}")
        typer.echo(f"\nAnswer:")
        typer.echo(response.answer)
    except Exception as exc:
        raise ResponseRuntimeError(f"Ask failed: {exc}") from exc


@app.command("summary")
def summary(ctx: typer.Context) -> None:
    """Display aggregate response processing statistics for this session."""
    try:
        runtime = _get_runtime(ctx)
        stats = runtime.summary()
        typer.echo(f"Total processed  : {stats['total_processed']}")
        typer.echo(f"Total duration   : {stats['total_duration_ms']}ms")
        typer.echo(f"Avg duration     : {stats['avg_duration_ms']}ms")
        if stats["by_classification"]:
            typer.echo("By classification:")
            for cls, count in sorted(stats["by_classification"].items()):
                typer.echo(f"  {cls}: {count}")
    except Exception as exc:
        raise ResponseRuntimeError(f"Summary failed: {exc}") from exc


@app.command("explain")
def explain(ctx: typer.Context) -> None:
    """Show full metadata for the last processed response."""
    try:
        runtime = _get_runtime(ctx)
        detail = runtime.explain()
        if not detail:
            typer.echo("No response has been processed yet.")
            return
        typer.echo(json.dumps(detail, indent=2, default=str))
    except Exception as exc:
        raise ResponseRuntimeError(f"Explain failed: {exc}") from exc
