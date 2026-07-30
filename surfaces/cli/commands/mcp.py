"""praxis mcp — Serve the local Company Brain over stdio MCP.

This is what `praxis connect` wires into Claude Code/Cursor/etc as
{"command": "praxis", "args": ["mcp"]} — launched on demand, no daemon.

stdout carries ONLY newline-delimited JSON-RPC responses; every diagnostic
goes to stderr, matching the existing core/company_brain MCP server's
convention so client behavior is unaffected by which server is configured.

ponytail: no auto-pull-on-start here — this command serves whatever brain
artifact is already on disk (verifying its hash first). Run `praxis pull`
beforehand for the latest. Add throttled auto-pull + a workspace lockfile if
staleness or concurrent-launch races become a real complaint.
"""
from __future__ import annotations

import json
import sys

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Serve the Company Brain over stdio MCP.")


def _log(message: str) -> None:
    sys.stderr.write(f"[praxis-mcp] {message}\n")
    sys.stderr.flush()


@app.callback(invoke_without_command=True)
def mcp(ctx: typer.Context) -> None:
    """Run the stdio MCP server over the local brain artifact."""
    if ctx.invoked_subcommand is not None:
        return

    from surfaces.cli.core.errors import BrainError
    from praxis.brain.artifact import load_artifact
    from praxis.brain.mcp_server import BrainMCPServer

    brain_dir = container.get_brain_dir()
    try:
        brain = load_artifact(brain_dir, verify=True)
    except BrainError as exc:
        _log(str(exc))
        raise typer.Exit(1)

    def _count_skill_read(_name: str) -> None:
        # Local-only telemetry counter (ADR-0008); honours the opt-out, never
        # transmitted. The shared core writes the skill_reads meter itself and
        # calls back here so it never has to import a client service.
        from surfaces.cli.services.telemetry_service import TelemetryService
        TelemetryService().record_event("skill_read")

    def _local_actor():
        """Who this stdio server executes as (S-M1) — the same profile `whoami`
        and `skills approve` resolve, so the executor and the certifier are the
        same kind of name. None when no profile exists: the core then falls back
        to $PRAXIS_IDENTITY, and an unattributed execution stays unattributed."""
        from surfaces.cli.commands.skills import _load_identity
        ident = _load_identity(ctx)
        return ident.name if ident else None

    actor = _local_actor()
    server = BrainMCPServer(brain, on_skill_read=_count_skill_read)
    _log(f"Serving brain: {brain.manifest.knowledge_nodes} entities, {brain.manifest.claims} claims")

    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            _log(f"Bad JSON-RPC line: {exc}")
            continue

        try:
            response = server.handle_request(request, actor=actor)
        except Exception as exc:
            _log(f"Unhandled error: {exc}")
            response = {
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": str(exc)},
                "id": request.get("id"),
            }

        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
