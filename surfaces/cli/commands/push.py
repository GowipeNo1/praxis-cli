"""praxis push — Push the compiled Company Brain to its hosted repo.

Authentication priority (ADR-054):
  1. Praxis API session (recommended) — backend holds GitHub App private key
     and mediates all writes into praxis-ai. CLI uploads a tarball artifact.
  2. Legacy git push (dev/offline fallback) — direct git push using OAuth token.
     Used when no Praxis session exists.
"""
from __future__ import annotations

import typer

from surfaces.cli.app import container
from surfaces.cli.services.sync_service import SyncService

app = typer.Typer(help="Push the Company Brain artifact to its hosted repo.")


@app.callback(invoke_without_command=True)
def push(
    ctx: typer.Context,
    message: str = typer.Option(None, "--message", "-m", help="Commit message override."),
    auto: bool = typer.Option(False, "--auto", help="Execute hourly auto-push if due."),
    offline: bool = typer.Option(False, "--offline", help="Force direct git push (dev/offline mode)."),
) -> None:
    """Push the built brain artifact to the workspace's hosted brain repo."""
    # Parked until post-YC (ADR-0005): the api.praxis.in backend does not exist
    # yet; praxis runs fully local. Unpark by removing this guard.
    typer.echo(
        "Cloud sync is post-YC — praxis runs fully local.\n"
        "Use: praxis build → praxis connect → praxis mcp."
    )
    raise typer.Exit(0)
    if ctx.invoked_subcommand is not None:
        return
    console = container.context.console
    sync_svc = SyncService()

    if auto:
        if sync_svc.is_auto_push_due():
            console.console.print("\n[bold cyan]Executing Automated Hourly Push...[/bold cyan]")
            success = sync_svc.force_push(commit_msg=message or "auto-sync: hourly company brain update")
            if success:
                console.success("Automated hourly push complete.")
            else:
                console.warning("Automated hourly push failed or no changes found.")
        else:
            console.console.print("Automated hourly push not due yet (< 1 hour since last push).")
        return

    brain_dir = container.get_brain_dir()

    if not (brain_dir / "manifest.json").exists():
        console.warning("No brain artifact to push. Run `praxis build` first.")
        raise typer.Exit(1)

    import json
    manifest = json.loads((brain_dir / "manifest.json").read_text(encoding="utf-8"))
    workspace_id = manifest["workspace"]["id"]
    commit_msg = message or f"brain: build from workspace {workspace_id}"

    console.console.print(f"\n[bold]Pushing Company Brain[/bold] ({workspace_id})...\n")

    # ── Path 1: Praxis API (backend-mediated, ADR-054) ───────────────────────
    api_client = container.get_praxis_api_client()
    if not offline and api_client.is_authenticated():
        try:
            result = api_client.push_brain(workspace_id, brain_dir, commit_msg)
            if result.get("success"):
                sync_svc.force_push(commit_msg=commit_msg)
                repo_url = result.get("repo_url", "")
                console.success(f"Pushed via Praxis backend — {repo_url}")
            else:
                detail = result.get("detail", "unknown error")
                console.console.print(f"  [bold red]✗[/bold red] {detail}\n")
                raise typer.Exit(1)
            return
        except Exception as exc:
            console.warning(f"Praxis API push failed ({exc}). Falling back to direct git push.")

    # ── Path 2: Direct git push (legacy OAuth / dev mode) ────────────────────
    store = container.get_brain_store()
    result = store.push(workspace_id, brain_dir, commit_msg)

    if not result.success:
        console.console.print(f"  [bold red]✗[/bold red] {result.detail}\n")
        raise typer.Exit(1)

    sync_svc.force_push(commit_msg=commit_msg)
    console.success(f"{result.detail} — {result.repo_url}")
