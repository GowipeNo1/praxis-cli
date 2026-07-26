"""praxis push — push the sealed Company Brain to the serving gateway (ADR-0006).

Transient-local model: compilation stays on your machine (the raw repo never
crosses); only the hash-sealed artifact is uploaded, and on a confirmed upload
the local brain dir is removed (it is a deterministic, reproducible derivative —
`praxis build` regenerates it). Employees then consume via `praxis connect
--remote`, never holding the file.

Gateway URL comes from --remote or PRAXIS_CLOUD_URL; the bearer token from
PRAXIS_CLOUD_TOKEN (env only, never written to a file).
"""
from __future__ import annotations

import os
from typing import Optional

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Push the sealed Company Brain to the serving gateway.")


def _consume_hint(cfg: dict, base_url: str) -> str:
    """The `Consume it with:` command. `login`/`push` persist the endpoint to
    cloud.json and `praxis connect` reads it from there, so we don't reprint the
    raw gateway URL (infra detail) when a session is saved. Only fall back to the
    explicit URL when nothing is persisted, so a partner who pushed via env vars
    still has an endpoint to connect to."""
    return "praxis connect" if cfg.get("url") else f"praxis connect --remote {base_url}"


@app.callback(invoke_without_command=True)
def push(
    ctx: typer.Context,
    remote: Optional[str] = typer.Option(None, "--remote", help="Gateway base URL (else PRAXIS_CLOUD_URL)."),
    workspace: Optional[str] = typer.Option(None, "--workspace", "-w", help="Workspace id (else read from the manifest)."),
    keep: bool = typer.Option(False, "--keep", help="Keep the local brain dir instead of deleting it after upload."),
) -> None:
    """Upload the built brain artifact to the gateway; delete the local copy on success."""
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

    brain_dir = container.get_brain_dir()
    if not (brain_dir / "manifest.json").exists():
        console.warning("No brain artifact to push. Run `praxis build` first.")
        raise typer.Exit(1)

    workspace_id = workspace or cfg.get("workspace") or cloud_client.manifest_workspace_id(brain_dir)
    if not workspace_id:
        console.warning("Could not resolve a workspace id. Pass --workspace <id>.")
        raise typer.Exit(1)

    console.console.print(f"\n[bold]Pushing sealed brain[/bold] ({workspace_id}) → {base_url}\n")
    try:
        brain_hash = cloud_client.push(
            brain_dir, base_url, token, workspace_id=workspace_id, delete_after=not keep,
        )
    except cloud_client.CloudError as exc:
        console.console.print(
            f"  [bold red]✗[/bold red] gateway rejected the push ({exc})\n"
            f"  Local brain kept at {brain_dir} — nothing was removed.\n"
        )
        raise typer.Exit(1)
    except BrainError as exc:  # upload could not be confirmed — see cloud_client.push
        console.console.print(
            f"  [bold red]✗[/bold red] upload not confirmed — {exc}\n"
            f"  Nothing was removed. Retry, or `praxis push --keep` to upload without deleting.\n"
        )
        raise typer.Exit(1)
    except Exception as exc:  # noqa: BLE001 — surface transport/pack failures cleanly
        console.console.print(
            f"  [bold red]✗[/bold red] {exc}\n"
            f"  Local brain kept at {brain_dir} — nothing was removed.\n"
        )
        raise typer.Exit(1)

    console.success(f"Pushed and sealed — brain_hash {brain_hash[:12]}…")

    # Record that a push actually happened, so the onboarding checklist can tick "push"
    # on real evidence instead of inferring it from the brain merely existing.
    try:
        marker_dir = container.get_brain_dir()
        marker_dir.mkdir(parents=True, exist_ok=True)  # push may have deleted the local copy
        (marker_dir / ".pushed").write_text(brain_hash, encoding="utf-8")
    except Exception:
        pass  # marker is cosmetic — never fail a successful push over it

    # Auto-sync: after the first push, every `git push` re-syncs the brain. Skipped when
    # this push was itself triggered by the hook (PRAXIS_AUTOSYNC set).
    if not os.environ.get("PRAXIS_AUTOSYNC"):
        from surfaces.cli.services import autosync_service
        repo_root = autosync_service.find_repo_root()
        status = autosync_service.install_pre_push_hook(repo_root) if repo_root else None
        if status == "enabled":
            console.console.print("  [dim]Auto-sync enabled: every `git push` now re-syncs the brain.[/dim]")
        elif status is None:
            console.console.print("  [dim]Tip: run inside your git repo so auto-sync installs on push.[/dim]")

    if keep:
        console.console.print(f"  Local brain kept at {brain_dir}\n")
    else:
        console.console.print(
            f"  Local brain removed ({brain_dir}); the endpoint is now the single source.\n"
            f"  Consume it with: {_consume_hint(cfg, base_url)}\n"
        )
