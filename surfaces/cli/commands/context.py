"""CLI commands for the Praxis OS Context Runtime."""
from __future__ import annotations
import json
from typing import Optional

import typer

from surfaces.cli.core.errors import ContextRuntimeError

app = typer.Typer(
    name="context",
    help="Context assembly — build structured context for AI connectors.",
)


def _get_runtime(ctx: typer.Context):
    return ctx.obj.get_context_runtime()


@app.command("build")
def build(
    ctx: typer.Context,
    question: str = typer.Argument(..., help="Natural language question to assemble context for"),
    workspace: str = typer.Option("default", "--workspace", "-w"),
    repository: str = typer.Option("", "--repo", "-r"),
    no_knowledge: bool = typer.Option(False, "--no-knowledge", help="Exclude knowledge retrieval"),
    no_memory: bool = typer.Option(False, "--no-memory", help="Exclude memory records"),
    no_policies: bool = typer.Option(False, "--no-policies", help="Exclude policy state"),
    include_workflows: bool = typer.Option(False, "--workflows", help="Include workflow state"),
    include_events: bool = typer.Option(False, "--events", help="Include recent events"),
    memory_limit: int = typer.Option(20, "--memory-limit"),
    knowledge_limit: int = typer.Option(10, "--knowledge-limit"),
) -> None:
    """Assemble and display a ContextPackage for the given question."""
    try:
        runtime = _get_runtime(ctx)
        package = runtime.build(
            question,
            workspace=workspace,
            repository=repository,
            include_knowledge=not no_knowledge,
            include_memory=not no_memory,
            include_policies=not no_policies,
            include_workflows=include_workflows,
            include_events=include_events,
            memory_limit=memory_limit,
            knowledge_limit=knowledge_limit,
        )
        meta = package.metadata
        typer.echo(f"Context assembled for: \"{question}\"")
        if meta:
            typer.echo(f"  Sources : {', '.join(meta.sources_consulted) or 'none'}")
            typer.echo(f"  Duration: {meta.build_duration_ms}ms")
            typer.echo(f"  Knowledge records : {meta.knowledge_count}")
            typer.echo(f"  Memory records    : {meta.memory_count}")
            typer.echo(f"  Policy evaluations: {meta.policy_count}")
            typer.echo(f"  Workflow entries  : {meta.workflow_count}")
            typer.echo(f"  Event records     : {meta.event_count}")
    except Exception as exc:
        raise ContextRuntimeError(f"Context build failed: {exc}") from exc


@app.command("render")
def render(
    ctx: typer.Context,
    question: str = typer.Argument(..., help="Question to assemble and render"),
    workspace: str = typer.Option("default", "--workspace", "-w"),
    repository: str = typer.Option("", "--repo", "-r"),
) -> None:
    """Assemble context and produce a human-readable text rendering."""
    try:
        runtime = _get_runtime(ctx)
        package = runtime.build(question, workspace=workspace, repository=repository)
        text = runtime.render(package)
        typer.echo(text)
    except Exception as exc:
        raise ContextRuntimeError(f"Context render failed: {exc}") from exc


@app.command("summary")
def summary(ctx: typer.Context) -> None:
    """Display aggregate context build statistics for this session."""
    try:
        runtime = _get_runtime(ctx)
        stats = runtime.summary()
        typer.echo(f"Total builds     : {stats['total_builds']}")
        typer.echo(f"Total duration   : {stats['total_duration_ms']}ms")
        typer.echo(f"Average duration : {stats['avg_duration_ms']}ms")
        typer.echo(f"Workspace        : {stats['workspace']}")
    except Exception as exc:
        raise ContextRuntimeError(f"Context summary failed: {exc}") from exc


@app.command("explain")
def explain(ctx: typer.Context) -> None:
    """Show metadata for the last context build operation."""
    try:
        runtime = _get_runtime(ctx)
        detail = runtime.explain()
        if not detail:
            typer.echo("No context build has been performed yet.")
            return
        typer.echo(json.dumps(detail, indent=2, default=str))
    except Exception as exc:
        raise ContextRuntimeError(f"Context explain failed: {exc}") from exc
