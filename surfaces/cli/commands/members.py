"""praxis members — share a workspace you own with teammates (ADR-0007).

Read-only sharing: a member's agent serves and pulls the certified brain (executes
skills you certified), but only you — the owner — can push. Gateway URL + session
token come from `praxis login --remote` (~/.praxis/cloud.json); env
PRAXIS_CLOUD_URL / PRAXIS_CLOUD_TOKEN still win.
"""
from __future__ import annotations

import os
from typing import Optional

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Share a workspace you own with teammates (read-only).")


@app.command()
def add(
    login: str = typer.Argument(..., help="GitHub username to grant read access."),
    workspace: Optional[str] = typer.Option(None, "--workspace", "-w", help="Workspace id (else the one from login)."),
    remote: Optional[str] = typer.Option(None, "--remote", help="Gateway base URL (else PRAXIS_CLOUD_URL / cloud.json)."),
) -> None:
    """Grant a GitHub user read access to your workspace."""
    console = container.context.console
    from surfaces.cli.services import cloud_client

    cfg = cloud_client.load_cloud_config()  # persisted by `praxis login --remote`
    base_url = remote or os.environ.get("PRAXIS_CLOUD_URL") or cfg.get("url")
    token = os.environ.get("PRAXIS_CLOUD_TOKEN") or cfg.get("token")
    if not base_url or not token:
        console.warning("Not logged in. Run `praxis login --remote <gateway-url>` first.")
        raise typer.Exit(1)

    workspace_id = workspace or cfg.get("workspace")
    if not workspace_id:
        console.warning("Could not resolve a workspace id. Pass --workspace <id>.")
        raise typer.Exit(1)

    try:
        out = cloud_client.add_member(base_url, token, workspace_id, login=login)
    except cloud_client.CloudError as exc:
        console.console.print(f"  [bold red]✗[/bold red] gateway rejected the share ({exc})\n")
        raise typer.Exit(1)
    except Exception as exc:  # noqa: BLE001 — surface transport failures cleanly
        console.console.print(f"  [bold red]✗[/bold red] {exc}\n")
        raise typer.Exit(1)

    if out.get("added"):
        console.success(f"Shared {workspace_id} with {login} (github id {out['github_id']}) — read-only.")
    else:
        console.console.print(f"  {login} already had access to {workspace_id}.\n")
