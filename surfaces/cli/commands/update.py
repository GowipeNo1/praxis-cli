import typer
from surfaces.cli.core.console import console_ui
from surfaces.cli.services.update_service import UpdateService, current_version

app = typer.Typer(help="Update Praxis CLI.")

@app.callback(invoke_without_command=True)
def update():
    """Check for Praxis CLI updates and perform upgrade."""
    console_ui.console.print("\n[bold]Checking for Updates[/bold]\n")
    
    service = UpdateService()
    gen = service.check_for_updates()
    status = f"Praxis is up to date (Version {current_version()})"

    with console_ui.progress_bar() as progress:
        task = progress.add_task("[cyan]Connecting to registry...", total=100)
        # Drive the generator with next() — a `for` loop swallows StopIteration, so its
        # return value (the real "Update available"/"up to date" status) would be lost.
        while True:
            try:
                progress.update(task, completed=next(gen))
            except StopIteration as e:
                if e.value:
                    status = e.value
                break

    console_ui.success(status)
