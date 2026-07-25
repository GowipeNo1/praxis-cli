"""praxis ask — answer a question from the compiled Company Brain.

Default path (ADR-0010): deterministic retrieval over the sealed brain. No model,
no API key, no network — the answer *is* the stored claims, quoted verbatim with
their permalinks, and a plain refusal when the brain holds no matching evidence.
Cite-or-refuse is the mechanism here, not a prompt instruction a model may ignore.

`--live` opts in to the full OS pipeline instead:
  Context Runtime → Prompt Formatter → Connector Runtime → Response Runtime
"""
from __future__ import annotations
import json

import typer

app = typer.Typer(name="ask", help="Ask a question. Get a dramatically better answer.")

_BRAIN_RESULT_LIMIT = 5


def _answer_from_brain(ctx: typer.Context, question: str, raw: bool) -> None:
    """Answer from the compiled brain — zero inference, zero network (ADR-0010).

    Retrieval is `BrainMCPServer`'s own tool surface, so a human at the terminal
    and an agent over MCP get the same ranked claims from the same code.
    """
    from surfaces.cli.commands.explain import render_evidence
    from surfaces.cli.core.console import console_ui
    from surfaces.cli.core.errors import BrainError
    from surfaces.cli.runtime.brain.artifact import load_artifact
    from surfaces.cli.runtime.brain.mcp_server import BrainMCPServer

    console = console_ui.console

    try:
        brain = load_artifact(ctx.obj.get_brain_dir(), verify=False)
    except BrainError:
        console.print(
            "\n  No brain artifact yet — nothing has been compiled.\n\n"
            "  [bold]Next:[/bold]\n"
            "    praxis init             [dim]# register this repo (once per project)[/dim]\n"
            "    praxis build            [dim]# compile it into your Company Brain[/dim]\n"
            "    praxis ask \"<question>\" [dim]# then ask again[/dim]\n"
        )
        raise typer.Exit(1)

    claims = BrainMCPServer(brain).call_tool(
        "search", {"query": question, "limit": _BRAIN_RESULT_LIMIT}
    )["results"]

    if raw:
        typer.echo(json.dumps({
            "question": question,
            "mode": "brain",
            "claims": claims,
            "brain_hash": brain.manifest.brain_hash,
            "compiled": {
                "entities": brain.manifest.knowledge_nodes,
                "claims": brain.manifest.claims,
            },
        }, indent=2, default=str))
        return

    from rich.markup import escape

    console.print(f"\n[bold]?[/bold] {escape(question)}\n")

    if not claims:
        # A refusal is a first-class answer: say so, cite nothing, invent nothing.
        console.print(
            f"  No claims in your Company Brain match this question "
            f"({brain.manifest.knowledge_nodes} entities, {brain.manifest.claims} claims compiled).\n\n"
            "  [bold]Next:[/bold]\n"
            "    praxis build --docs .   [dim]# compile this repo's markdown into the brain[/dim]\n"
            "    praxis explain <topic>  [dim]# browse what the brain does hold[/dim]\n"
        )
        return

    noun = "claim" if len(claims) == 1 else "claims"
    console.print(f"  [dim]{len(claims)} {noun} from your Company Brain — no model was called.[/dim]\n")
    for c in claims:
        console.print(
            f"  [green]•[/green] [cyan]{escape(c['subject'])}[/cyan] "
            f"[dim]·[/dim] [dim]{escape(c['predicate'])}[/dim] "
            f"[dim]· confidence {c['confidence']:.2f}[/dim]"
        )
        # limit=None: an answer truncated mid-sentence is a wrong answer.
        console.print(f"      {render_evidence(c['object'], limit=None)}")
        if c["evidence_url"]:
            console.print(f"      [dim]↳ {escape(c['evidence_url'])}[/dim]")
        else:
            console.print("      [dim]↳ (no permalink — this claim cannot be certified)[/dim]")
    console.print("")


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
        False, "--live",
        help="Answer with an AI model instead of the brain (requires a local model or API key)",
    ),
    threshold: float = typer.Option(0.5, "--threshold", "-t"),
    no_routing: bool = typer.Option(False, "--no-routing"),
    raw: bool = typer.Option(False, "--raw", help="Output full AIResponse as JSON"),
) -> None:
    """Ask a question and get an answer from your Company Brain.

    By default the answer comes from the compiled brain itself: the matching
    claims, quoted verbatim with their evidence permalinks. No model runs, so
    this works offline with nothing installed but praxis — and it cannot invent
    an answer, because everything printed was compiled from your sources.

    Use --live to send the question to an AI model instead.

    Examples:
      praxis ask \"Where is authentication implemented?\"
      praxis ask \"What changed last week?\" --connector claude --live
      praxis ask \"What policies are active?\" --raw
    """
    if not live:
        _answer_from_brain(ctx, question, raw)
        return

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

    try:
        response = runtime.process(query)
    except NotImplementedError as exc:
        # --live with no local model running: report the connector's reason, not a traceback.
        typer.echo("")
        typer.echo(f"✗ No live model available: {exc}")
        typer.echo("  Start a local model, or drop --live to see the dry-run stub.")
        raise typer.Exit(1)

    if raw:
        typer.echo(json.dumps(response.to_dict(), indent=2, default=str))
        return

    # ── Formatted output ──────────────────────────────────────────────────────
    # A dry run calls no model. Label it — the unlabelled case used to be the dry run,
    # so a canned stub read as a real answer.
    mode = " [DRY RUN — no model called]" if response.dry_run else " [LIVE]"
    conf_label = _confidence_label(response.confidence)

    typer.echo("")
    typer.echo(f"? {question}")
    typer.echo("")

    # Main answer
    for line in response.answer.splitlines():
        typer.echo(f"  {line}")

    typer.echo("")

    # Metadata row. Never print a confidence figure for a dry run — there is no
    # measurement behind it.
    confidence_cell = (
        "  Confidence : n/a (dry run)" if response.dry_run
        else f"  Confidence : {response.confidence:.2f} ({conf_label})"
    )
    typer.echo(
        f"{confidence_cell}"
        f"  │  Connector: {response.connector_id}{mode}"
        f"  │  Duration: {response.duration_ms}ms"
    )
    if response.dry_run:
        typer.echo(
            "  [no model was called — start a local model and re-run with --live "
            "for a real answer]"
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
