"""praxis pull — Pull the hosted Company Brain into the local workspace."""
from __future__ import annotations

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Pull the Company Brain artifact from its hosted repo.")


@app.callback(invoke_without_command=True)
def pull(ctx: typer.Context) -> None:
    """Pull the workspace's hosted brain repo, verifying its integrity on load."""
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
    brain_dir = container.get_brain_dir()
    store = container.get_brain_store()

    from surfaces.cli.core.workspace import WorkspaceRepository
    from surfaces.cli.services.workspace_service import WorkspaceService
    ws_repo = WorkspaceRepository(container.context.workspace_dir.parent / "workspaces")
    ws_service = WorkspaceService(container.context.config_provider, ws_repo)
    workspace_id = ws_service.get_active_workspace()

    console.console.print(f"\n[bold]Pulling Company Brain[/bold] ({workspace_id})...\n")
    result = store.pull(workspace_id, brain_dir)

    if not result.success:
        console.console.print(f"  [bold red]✗[/bold red] {result.detail}\n")
        raise typer.Exit(1)

    from surfaces.cli.runtime.brain.artifact import load_artifact
    from surfaces.cli.core.errors import BrainError
    try:
        brain = load_artifact(brain_dir, verify=True)
    except BrainError as exc:
        console.console.print(f"  [bold red]✗[/bold red] {exc}\n")
        raise typer.Exit(1)

    console.success(
        f"Pulled and verified — {brain.manifest.knowledge_nodes} entities · "
        f"{brain.manifest.claims} claims"
    )
    console.console.print(f"  [bold]Source:[/bold] {result.repo_url}\n")
