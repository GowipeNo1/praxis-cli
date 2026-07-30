"""praxis members — see, grant, and withdraw access to a workspace you own.

Read-only sharing (ADR-0007): a member's agent serves and pulls the certified
brain (executes skills you certified), but only you — the owner — can push, and
only you can list or change the membership (S-M2). Gateway URL + session token
come from `praxis login --remote` (~/.praxis/cloud.json); env PRAXIS_CLOUD_URL /
PRAXIS_CLOUD_TOKEN still win.
"""
from __future__ import annotations

import os
from typing import Optional

import typer

from surfaces.cli.app import container

app = typer.Typer(help="See, grant, and withdraw access to a workspace you own.")

WORKSPACE_OPT = typer.Option(None, "--workspace", "-w", help="Workspace id (else the one from login).")
REMOTE_OPT = typer.Option(None, "--remote", help="Gateway base URL (else PRAXIS_CLOUD_URL / cloud.json).")


def _session(remote: Optional[str], workspace: Optional[str]):
    """(base_url, token, workspace_id) from --remote/env/cloud.json, or exit(1)."""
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
    return base_url, token, workspace_id


def _call(fn, *args, **kwargs):
    """Run a gateway call, turning transport/authz failures into a clean exit(1)."""
    from surfaces.cli.services import cloud_client

    console = container.context.console
    try:
        return fn(*args, **kwargs)
    except cloud_client.CloudError as exc:
        console.console.print(f"  [bold red]✗[/bold red] gateway refused ({exc})\n")
        raise typer.Exit(1)
    except Exception as exc:  # noqa: BLE001 — surface transport failures cleanly
        console.console.print(f"  [bold red]✗[/bold red] {exc}\n")
        raise typer.Exit(1)


@app.command()
def add(
    login: str = typer.Argument(..., help="GitHub username to grant read access."),
    workspace: Optional[str] = WORKSPACE_OPT,
    remote: Optional[str] = REMOTE_OPT,
) -> None:
    """Grant a GitHub user read access to your workspace."""
    from surfaces.cli.services import cloud_client

    console = container.context.console
    base_url, token, workspace_id = _session(remote, workspace)
    out = _call(cloud_client.add_member, base_url, token, workspace_id, login=login)
    if out.get("added"):
        console.success(f"Shared {workspace_id} with {login} (github id {out['github_id']}) — read-only.")
    else:
        console.console.print(f"  {login} already had access to {workspace_id}.\n")


@app.command("list")
def list_(
    workspace: Optional[str] = WORKSPACE_OPT,
    remote: Optional[str] = REMOTE_OPT,
) -> None:
    """Show who has access to your workspace (owner-only)."""
    from surfaces.cli.services import cloud_client

    console = container.context.console
    base_url, token, workspace_id = _session(remote, workspace)
    out = _call(cloud_client.list_members, base_url, token, workspace_id)
    console.console.print(f"\n  [bold]{out['workspace_id']}[/bold]")
    console.console.print(f"    owner   {out.get('owner')}")
    members = out.get("members") or []
    if not members:
        console.console.print("    members (none — only you)\n")
        return
    for member in members:
        console.console.print(f"    member  {member}  (read-only)")
    console.console.print("")


@app.command()
def remove(
    login: str = typer.Argument(..., help="GitHub username to withdraw access from."),
    workspace: Optional[str] = WORKSPACE_OPT,
    remote: Optional[str] = REMOTE_OPT,
) -> None:
    """Withdraw a member's access — effective on their next request."""
    from surfaces.cli.services import cloud_client

    console = container.context.console
    base_url, token, workspace_id = _session(remote, workspace)
    out = _call(cloud_client.remove_member, base_url, token, workspace_id, login=login)
    if out.get("removed"):
        console.success(f"Removed {login} (github id {out['github_id']}) from {workspace_id}.")
    else:
        console.console.print(f"  {login} was not a member of {workspace_id}.\n")
