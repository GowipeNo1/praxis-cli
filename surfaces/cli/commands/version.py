import platform
import typer
from surfaces.cli.app import container
from surfaces.cli.services.update_service import current_version

def _cli_version() -> str:
    # Single source of truth (fixes the old pkg_version("praxis") — the package is
    # named "praxis-cli", so that always fell through to "dev").
    return current_version()

app = typer.Typer(help="Display version details.")

@app.callback(invoke_without_command=True)
def version():
    """Display CLI and environment version info."""
    service = container.get_config_service()
    workspace_path = service.get_value("workspace_path") or "N/A"
    active_workspace = service.get_value("active_workspace") or "N/A"
    console = container.context.console
    
    console.console.print("\n[bold magenta]Praxis CLI[/bold magenta]")
    console.console.print(f"  [bold]Version:[/bold]    {_cli_version()}")
    console.console.print(f"  [bold]Python:[/bold]     {platform.python_version()}")
    console.console.print(f"  [bold]Platform:[/bold]   {platform.platform()}")
    console.console.print(f"  [bold]Workspace:[/bold]  {workspace_path} ({active_workspace})")
