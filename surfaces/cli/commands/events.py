"""CLI adapter for praxis events <subcommand>."""
import json
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Inspect and publish reactive repository event notifications.")


@app.command(name="list")
def list_events():
    """List active event subscriptions."""
    console = container.context.console
    runtime = container.get_event_runtime()

    console.console.print("\n[bold]Active Event Subscriptions:[/bold]\n")
    subs = runtime._service._registry.get_subscriptions()
    if not subs:
        console.console.print("  [yellow]No active event subscriptions.[/yellow]")
    else:
        for s in subs:
            status = "enabled" if s.enabled else "disabled"
            types = ", ".join(s.event_types)
            console.console.print(f"  ● [bold]{s.subscriber}[/bold] (Priority: {s.priority}) [{status}]")
            console.console.print(f"    Event Types: {types}")


@app.command(name="publish")
def publish_event(
    event_type: str = typer.Argument(..., help="Event type, e.g. FileCreated."),
    payload_json: str = typer.Argument(..., help="Payload JSON string."),
):
    """Publish a custom reactive event to the dispatcher."""
    console = container.context.console
    runtime = container.get_event_runtime()

    try:
        payload = json.loads(payload_json)
    except Exception as e:
        console.console.print(f"  [red]Invalid payload JSON: {e}[/red]")
        raise typer.Exit(code=31)

    from surfaces.cli.runtime.event.contracts.event_contract import EventContract
    import datetime
    import uuid

    evt = EventContract(
        event_id=f"evt_cli_{uuid.uuid4().hex[:8]}",
        type=event_type,
        source="cli",
        timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        payload=payload,
    )

    console.console.print(f"\n[bold]Publishing event:[/bold] {event_type} ({evt.event_id})\n")
    res = runtime.publish(evt)

    console.console.print(f"  ● Status: {res.status}")
    console.console.print(f"  ● Duration: {res.duration}ms")
    console.console.print(f"  ● Executed Handlers ({len(res.handlers)}):")
    for h in res.handlers:
        console.console.print(f"    - [bold]{h.get('subscriber')}[/bold] ➔ {h.get('status')}")


@app.command(name="history")
def show_history():
    """List historical published event records."""
    console = container.context.console
    runtime = container.get_event_runtime()

    console.console.print("\n[bold magenta]Event Publication History:[/bold magenta]\n")
    hist = runtime.history()
    if not hist:
        console.console.print("  [yellow]No events recorded yet.[/yellow]")
    else:
        for e in hist:
            console.console.print(f"  ● {e.timestamp} ➔ [bold]{e.type}[/bold] ({e.event_id}) from {e.source}")


@app.command(name="replay")
def replay_event(
    event_id: str = typer.Argument(..., help="Event ID to replay."),
):
    """Replay and redispatch a past event."""
    console = container.context.console
    runtime = container.get_event_runtime()

    console.console.print(f"\n[bold]Replaying event:[/bold] {event_id}\n")
    try:
        res = runtime.replay(event_id)
        console.console.print(f"  ● Replay Status: {res.status}")
        console.console.print(f"  ● Duration:      {res.duration}ms")
    except Exception as e:
        console.console.print(f"  [red]Replay failed: {e}[/red]")
        raise typer.Exit(code=32)


@app.command(name="explain")
def explain_events():
    """Explain last dispatched event diagnostics summary."""
    console = container.context.console
    runtime = container.get_event_runtime()

    diag = runtime.explain()
    console.console.print("\n[bold magenta]Last Event Execution Diagnostics:[/bold magenta]\n")
    if not diag:
        console.console.print("  [yellow]No events evaluated in this process lifecycle context yet.[/yellow]")
    else:
        console.console.print(f"  ● Event Type:    {diag.get('diagnostics', {}).get('type')}")
        console.console.print(f"  ● Event ID:      {diag.get('diagnostics', {}).get('event_id')}")
        console.console.print(f"  ● Dispatch Status: {diag.get('status')}")
        console.console.print(f"  ● Match Counts:   {diag.get('diagnostics', {}).get('subscribers_matched')}")
