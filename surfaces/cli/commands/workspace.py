import sys
import typer
from surfaces.cli.app import container
from typing import Optional

app = typer.Typer(help="Manage Praxis workspaces.")

@app.command(name="create")
def create_workspace(
    name: str,
    org: Optional[str] = typer.Option(None, "--org", "-o", help="Organization name"),
    scope: str = typer.Option("personal", "--scope", "-s", help="Workspace scope: 'personal' or 'org'")
):
    """Create a new workspace project with user-defined name and scope (personal vs org)."""
    console = container.context.console
    console.console.print(f"\n[bold]Creating Workspace: {name} (Scope: {scope})[/bold]\n")
    
    service = container.get_workspace_service()
    
    # 1. Validate Name
    service.validate_name(name)
    console.success("Name validated")
    
    # 2. Create dirs/metadata
    contract = service.create_workspace(name, org=org, scope=scope)
    console.success(f"Directory created (Scope: {contract.scope}, Org/User: {contract.organization or 'default'})")
    console.success("Metadata initialized")
    
    # 3. Switch active workspace
    service.use_workspace(name)
    console.success("Workspace activated")
    
    console.console.print(f"\n[success]Workspace '{name}' Ready[/success]")
    console.console.print("[success]Workspace Ready[/success]")

@app.command(name="list")
def list_workspaces():
    """List all workspace projects."""
    service = container.get_workspace_service()
    workspaces = service.list_workspaces()
    active = service.get_active_workspace()
    
    console = container.context.console
    console.console.print("\n[bold]Workspaces[/bold]\n")
    
    # Auto-initialize default if workspace directory is empty
    if not workspaces:
        try:
            service.create_workspace("default")
            workspaces = ["default"]
        except Exception:
            pass
            
    for name in workspaces:
        if name.lower() == active.lower():
            console.console.print(f"  [bold green]●[/bold green] {name}")
        else:
            console.console.print(f"  [white]○[/white] {name}")
            
    console.console.print(f"\n[bold]Active:[/bold] {active}")

@app.command(name="show")
def show_workspace(name: str = typer.Argument(None)):
    """Show details for active or specified workspace."""
    service = container.get_workspace_service()
    ws_name = name or service.get_active_workspace()
    
    contract = service.show_workspace(ws_name)
    console = container.context.console
    
    console.console.print(f"\n[bold magenta]Workspace: {contract.name}[/bold magenta]")
    console.console.print(f"  [bold]ID:[/bold]          {contract.id}")
    console.console.print(f"  [bold]Organization:[/bold]{contract.organization or 'praxis-ai'}")
    console.console.print(f"  [bold]Version:[/bold]     {contract.version}")
    console.console.print(f"  [bold]Created At:[/bold]  {contract.created_at}")
    console.console.print(f"  [bold]Updated At:[/bold]  {contract.updated_at}")
    console.console.print(f"  [bold]Status:[/bold]      {contract.status}")

@app.command(name="use")
def use_workspace(name: str):
    """Switch active workspace."""
    service = container.get_workspace_service()
    service.use_workspace(name)
    container.context.console.success(f"Switched active workspace to: {name}")

@app.command(name="rename")
def rename_workspace(old_name: str, new_name: str):
    """Rename a workspace project."""
    service = container.get_workspace_service()
    service.rename_workspace(old_name, new_name)
    container.context.console.success(f"Workspace '{old_name}' successfully renamed to '{new_name}'.")

@app.command(name="delete")
def delete_workspace(name: str):
    """Delete a workspace project safely."""
    service = container.get_workspace_service()
    service.delete_workspace(name)
    container.context.console.success(f"Workspace '{name}' safely deleted.")
