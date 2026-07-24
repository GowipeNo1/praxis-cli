"""praxis pull — pull the sealed Company Brain from the serving gateway (ADR-0006).

Explicit opt-in (offline / inspection), NOT the default consumption path — that
is `praxis connect --remote`, which serves fileless. `pull` downloads the sealed
artifact, unpacks it into the local brain dir, and re-checks the ADR-0003 seal
(`load_artifact(verify=True)`), so a tampered blob fails closed on your machine.

Gateway URL comes from --remote or PRAXIS_CLOUD_URL; the bearer token from
PRAXIS_CLOUD_TOKEN (env only).
"""
from __future__ import annotations

import os
from typing import Optional

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Pull the sealed Company Brain from the serving gateway.")


@app.callback(invoke_without_command=True)
def pull(
    ctx: typer.Context,
    remote: Optional[str] = typer.Option(None, "--remote", help="Gateway base URL (else PRAXIS_CLOUD_URL)."),
    workspace: Optional[str] = typer.Option(None, "--workspace", "-w", help="Workspace id (else active workspace)."),
) -> None:
    """Download, unpack, and integrity-verify the workspace's sealed brain."""
    if ctx.invoked_subcommand is not None:
        return
    console = container.context.console
    from surfaces.cli.services import cloud_client
    from surfaces.cli.core.errors import BrainError

    cfg = cloud_client.load_cloud_config()  # persisted by `praxis login --remote`
    base_url = remote or os.environ.get("PRAXIS_CLOUD_URL") or cfg.get("url")
    if not base_url:
        console.warning("No gateway URL. Run `praxis login --remote <url>`, pass --remote <url>, or set PRAXIS_CLOUD_URL.")
        raise typer.Exit(1)
    token = os.environ.get("PRAXIS_CLOUD_TOKEN") or cfg.get("token")

    workspace_id = workspace or cfg.get("workspace")
    if not workspace_id:
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(container.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(container.context.config_provider, ws_repo)
        workspace_id = ws_service.get_active_workspace()

    brain_dir = container.get_brain_dir()
    console.console.print(f"\n[bold]Pulling sealed brain[/bold] ({workspace_id}) ← {base_url}\n")
    try:
        brain = cloud_client.pull(workspace_id, base_url, token, brain_dir)
    except cloud_client.CloudError as exc:
        console.console.print(f"  [bold red]✗[/bold red] gateway rejected the pull ({exc})\n")
        raise typer.Exit(1)
    except BrainError as exc:
        console.console.print(f"  [bold red]✗[/bold red] integrity check failed — {exc}\n")
        raise typer.Exit(1)

    console.success(
        f"Pulled and verified — {brain.manifest.knowledge_nodes} entities · "
        f"{brain.manifest.claims} claims"
    )
