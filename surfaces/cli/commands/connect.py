"""praxis connect — wire AI tools to your Company Brain via MCP.

Supports Claude Code, Claude Desktop, Cursor, Codex, and Antigravity.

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
    remote: Optional[str] = typer.Option(None, "--remote", help="Serve fileless from a gateway URL (else local stdio)."),
    workspace: Optional[str] = typer.Option(None, "--workspace", "-w", help="Workspace id for --remote (else PRAXIS_CLOUD_WORKSPACE)."),
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Connect AI tools (Claude Code) to your Company Brain over MCP.

    Default writes a local stdio entry (`praxis mcp`). With --remote <url> the
    tool serves straight from the cloud gateway (ADR-0006) — no local brain dir.
    """
    import os

    from surfaces.cli.services.connect_service import ConnectService
    from surfaces.cli.services import cloud_client
    from surfaces.cli.core.errors import ConnectError

    svc = ConnectService()
    # A persisted `praxis login --remote` session makes the gateway the default.
    cfg = cloud_client.load_cloud_config()
    remote = remote or cfg.get("url")
    token = (os.environ.get("PRAXIS_CLOUD_TOKEN") or cfg.get("token")) if remote else None
    workspace_id = (workspace or os.environ.get("PRAXIS_CLOUD_WORKSPACE") or cfg.get("workspace")) if remote else None
    conn = lambda tid: svc.connect(tid, remote=remote, token=token, workspace_id=workspace_id)

    try:
        if list_tools:
            _show_status(svc, json_out)
            return

        if remove:
            result = svc.remove(remove)
            _show_results([result], json_out)
            return

        if remote and not token:
            typer.echo("  Note: PRAXIS_CLOUD_TOKEN not set — writing a gateway entry with no auth header.", err=True)

        if tool:
            results = [conn(tool)]
        else:
            # Fan out over every detected tool. One tool that can't take this
            # config (e.g. Codex can't serve from a remote gateway) must be
            # skipped with its reason, never abort the whole batch.
            from surfaces.cli.contracts.connect_contract import ConnectResult

            results = []
            for t in svc.targets():
                try:
                    results.append(conn(t.id))
                except ConnectError as exc:
                    results.append(ConnectResult(
                        target_id=t.id, display_name=t.display_name,
                        action="skipped", config_path=str(t.config_path),
                        detail=str(exc),
                    ))
        _show_results(results, json_out)

        if any(r.action == "configured" for r in results):
            typer.echo("  Restart the tool to load the Company Brain MCP server.")
            typer.echo("")
        elif results and all(r.action == "skipped" for r in results):
            typer.echo("  No supported AI tool found. Install Claude Code, or configure")
            typer.echo("  MCP manually — see docs/antigravity-mcp.md.")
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
