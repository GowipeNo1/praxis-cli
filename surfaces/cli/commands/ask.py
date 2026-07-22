"""praxis ask — Ask a question. Get a dramatically better answer.

This is the primary public entry point to the full OS pipeline:
  Context Runtime → Prompt Formatter → Connector Runtime → Response Runtime
"""
from __future__ import annotations
import json

import typer

app = typer.Typer(name="ask", help="Ask a question. Get a dramatically better answer.")


def _confidence_label(score: float) -> str:
    if score >= 0.8:
        return "HIGH"
    if score >= 0.5:
        return "MEDIUM"
    return "LOW"


@app.callback(invoke_without_command=True)
def ask(
    ctx: typer.Context,
    question: str = typer.Argument(..., help="Your question"),
    connector: str = typer.Option(
        "local", "--connector", "-c",
        help="AI connector to use (local | claude | openai | gemini | mcp)"
    ),
    workspace: str = typer.Option("default", "--workspace", "-w"),
    repository: str = typer.Option("", "--repo", "-r"),
    live: bool = typer.Option(
        False, "--live", help="Enable live AI call (requires API key)"
    ),
    threshold: float = typer.Option(0.5, "--threshold", "-t"),
    no_routing: bool = typer.Option(False, "--no-routing"),
    raw: bool = typer.Option(False, "--raw", help="Output full AIResponse as JSON"),
) -> None:
    """Ask a question and get an answer from your Company Brain.

    The Company Brain provides full organizational context — architecture, memory,
    policies, workflows — so the AI gives dramatically better answers than a
    standalone LLM would.

    Examples:
      praxis ask \"Where is authentication implemented?\"
      praxis ask \"What changed last week?\" --connector claude --live
      praxis ask \"What policies are active?\" --raw
    """
    from surfaces.cli.runtime.response.contracts.response_query import ResponseQuery
    container = ctx.obj
    runtime = container.get_response_runtime()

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

    if raw:
        typer.echo(json.dumps(response.to_dict(), indent=2, default=str))
        return

    # ── Formatted output ──────────────────────────────────────────────────────
    mode = "" if response.dry_run else " [LIVE]"
    conf_label = _confidence_label(response.confidence)

    typer.echo("")
    typer.echo(f"? {question}")
    typer.echo("")

    # Main answer
    for line in response.answer.splitlines():
        typer.echo(f"  {line}")

    typer.echo("")

    # Metadata row
    typer.echo(
        f"  Confidence : {response.confidence:.2f} ({conf_label})"
        f"  │  Connector: {response.connector_id}{mode}"
        f"  │  Duration: {response.duration_ms}ms"
    )

    if response.citations:
        refs = ", ".join(c.reference for c in response.citations[:5])
        typer.echo(f"  Citations  : {refs}")

    if response.actions:
        action_types = [a.action_type for a in response.actions]
        typer.echo(f"  Actions    : {action_types}")

    if response.routed_to:
        typer.echo(f"  Routed to  : {response.routed_to}")

    typer.echo("")
