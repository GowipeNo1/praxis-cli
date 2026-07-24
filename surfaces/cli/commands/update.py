import typer
from surfaces.cli.core.console import console_ui
from surfaces.cli.services.update_service import UpdateService, current_version

app = typer.Typer(help="Update Praxis CLI.")

@app.callback(invoke_without_command=True)
def update():
    """Check for Praxis CLI updates and perform upgrade."""
    console_ui.console.print("\n[bold]Checking for Updates[/bold]\n")
    
    service = UpdateService()
    progress_generator = service.check_for_updates()
    
    with console_ui.progress_bar() as progress:
        task = progress.add_task("[cyan]Connecting to registry...", total=100)
        # Consume the generator to advance progress
        try:
            for val in progress_generator:
                progress.update(task, completed=val)
        except StopIteration as e:
            # Reached final status return
            status = e.value
            console_ui.success(status)
            return
            
    # For safety, print default update status if generator finishes normally
    console_ui.success(f"Praxis is up to date (Version {current_version()})")
