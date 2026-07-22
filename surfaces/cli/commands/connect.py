"""praxis connect — wire AI tools to your Company Brain via MCP.

v1 supports Claude Code. Cursor/Codex/Gemini land in Sprint 50.

Examples:
  praxis connect            # configure all detected tools
  praxis connect claude     # configure one tool
  praxis connect --list     # show detection + configuration status
  praxis connect --remove claude
"""
from __future__ import annotations

import json
from typing import Optional

import typer

app = typer.Typer(name="connect", help="Connect AI tools to your Company Brain.")

_ICONS = {"configured": "✓", "removed": "✓", "unchanged": "○", "skipped": "−"}


@app.callback(invoke_without_command=True)
def connect(
    ctx: typer.Context,
    tool: Optional[str] = typer.Argument(None, help="Tool to configure (e.g. claude)"),
    list_tools: bool = typer.Option(False, "--list", "-l", help="Show tool status"),
    remove: Optional[str] = typer.Option(None, "--remove", "-r", help="Remove the Praxis entry from a tool"),
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Connect AI tools (Claude Code) to your Company Brain over MCP."""
    from surfaces.cli.services.connect_service import ConnectService
    from surfaces.cli.core.errors import ConnectError

    svc = ConnectService()

    try:
        if list_tools:
            _show_status(svc, json_out)
            return

        if remove:
            result = svc.remove(remove)
            _show_results([result], json_out)
            return

        if tool:
            results = [svc.connect(tool)]
        else:
            results = [svc.connect(t.id) for t in svc.targets()]
        _show_results(results, json_out)

        if any(r.action == "configured" for r in results):
            typer.echo("  Restart the tool to load the Company Brain MCP server.")
            typer.echo("")
    except ConnectError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(exc.exit_code)


def _show_status(svc, json_out: bool) -> None:
    status = svc.status()
    if json_out:
        typer.echo(json.dumps(status, indent=2))
        return
    typer.echo("")
    for s in status:
        detected = "✓ detected" if s["detected"] else "− not found"
        configured = "✓ connected" if s["configured"] else "○ not connected"
        typer.echo(f"  {s['display_name']:<14} {detected:<14} {configured}")
    typer.echo("")


def _show_results(results, json_out: bool) -> None:
    if json_out:
        typer.echo(json.dumps([r.to_dict() for r in results], indent=2))
        return
    typer.echo("")
    for r in results:
        icon = _ICONS.get(r.action, "?")
        typer.echo(f"  {icon} {r.display_name}: {r.detail}")
    typer.echo("")
