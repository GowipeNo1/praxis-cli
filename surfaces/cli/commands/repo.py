"""
CLI adapter for praxis repo <subcommand>.
All business logic is delegated to RepositoryService via Container.
"""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Manage repositories registered to the active workspace.")

STATUS_ICONS = {
    "healthy":  "[bold green]✓[/bold green]",
    "dirty":    "[bold yellow]~[/bold yellow]",
    "detached": "[bold yellow]⊙[/bold yellow]",
    "missing":  "[bold red]✗[/bold red]",
    "disabled": "[dim]○[/dim]",
}


@app.command(name="add")
def add_repository(
    path: str = typer.Argument(..., help="Path to the local Git repository."),
    name: str = typer.Option(None, "--name", "-n", help="Override repository name."),
):
    """Register a Git repository to the active workspace."""
    console = container.context.console
    service = container.get_repository_service()

    console.console.print(f"\n[bold]Adding Repository[/bold]\n")
    contract = service.add_repository(path, name)
    console.success(f"Repository '{contract.name}' registered")
    console.console.print(f"  [bold]Branch:[/bold]  {contract.branch}")
    console.console.print(f"  [bold]Status:[/bold]  {contract.status}")
    if contract.remote:
        console.console.print(f"  [bold]Remote:[/bold]  {contract.remote}")


@app.command(name="remove")
def remove_repository(
    name: str = typer.Argument(..., help="Repository name to remove."),
):
    """Unregister a repository from the active workspace."""
    service = container.get_repository_service()
    service.remove_repository(name)
    container.context.console.success(f"Repository '{name}' removed.")


@app.command(name="list")
def list_repositories():
    """List all registered repositories in the active workspace."""
    console = container.context.console
    service = container.get_repository_service()
    repos = service.list_repositories()

    console.console.print("\n[bold]Repositories[/bold]\n")
    if not repos:
        console.console.print("  [dim]No repositories registered.[/dim]")
        console.console.print("  [dim]Run: praxis repo add <path>[/dim]")
        return

    for r in repos:
        icon = STATUS_ICONS.get(r.status, "?")
        state = "" if r.enabled else " [dim](disabled)[/dim]"
        console.console.print(
            f"  {icon} [bold]{r.name}[/bold]{state}  "
            f"[dim]{r.branch}  {r.path}[/dim]"
        )


@app.command(name="show")
def show_repository(
    name: str = typer.Argument(..., help="Repository name."),
):
    """Show detailed metadata for a registered repository."""
    service = container.get_repository_service()
    r = service.show_repository(name)
    console = container.context.console

    console.console.print(f"\n[bold magenta]Repository: {r.name}[/bold magenta]")
    console.console.print(f"  [bold]ID:[/bold]             {r.id}")
    console.console.print(f"  [bold]Path:[/bold]           {r.path}")
    console.console.print(f"  [bold]Branch:[/bold]         {r.branch}")
    console.console.print(f"  [bold]Default Branch:[/bold] {r.default_branch}")
    console.console.print(f"  [bold]Commit:[/bold]         {r.commit}")
    console.console.print(f"  [bold]Remote:[/bold]         {r.remote or '(none)'}")
    console.console.print(f"  [bold]Status:[/bold]         {r.status}")
    console.console.print(f"  [bold]Enabled:[/bold]        {r.enabled}")
    console.console.print(f"  [bold]Registered:[/bold]     {r.registered_at}")
    console.console.print(f"  [bold]Last Sync:[/bold]      {r.last_sync}")


@app.command(name="sync")
def sync_repository(
    name: str = typer.Argument(..., help="Repository name to sync."),
):
    """Re-read live Git metadata and update the stored record."""
    service = container.get_repository_service()
    r = service.sync_repository(name)
    icon = STATUS_ICONS.get(r.status, "?")
    container.context.console.console.print(
        f"{icon} Synced [bold]{r.name}[/bold] — branch: {r.branch}, status: {r.status}"
    )


@app.command(name="enable")
def enable_repository(
    name: str = typer.Argument(..., help="Repository name to enable."),
):
    """Enable a previously disabled repository."""
    service = container.get_repository_service()
    service.enable_repository(name)
    container.context.console.success(f"Repository '{name}' enabled.")


@app.command(name="disable")
def disable_repository(
    name: str = typer.Argument(..., help="Repository name to disable."),
):
    """Disable a repository without removing it."""
    service = container.get_repository_service()
    service.disable_repository(name)
    container.context.console.success(f"Repository '{name}' disabled.")
