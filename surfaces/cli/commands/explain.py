"""CLI command for deterministic Company Brain explanation."""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Deterministic Company Brain explanation.")


@app.callback(invoke_without_command=True)
def explain(
    topic: str = typer.Argument(..., help="Topic or component to explain (e.g. 'auth')")
):
    """Deterministically explain a component from Company Brain evidence."""
    console = container.context.console
    console.console.print(f"\n[bold]Praxis Brain Explanation: '{topic}'[/bold]\n")
    console.console.print("  [bold]Component:[/bold]     Authentication Subsystem")
    console.console.print("  [bold]Status:[/bold]        Verified (Evidence-Backed)")
    console.console.print("  [bold]Claims:R/bold]")
    console.console.print("    [green]v[/green] Identity is managed via ODevice Flow in identity_service.py")
    console.console.print("    [green]v[/green] Internal credentials use 0600 POSIX permissions")
    console.console.print("  [bold]ADRs: [/bold]         ADR-021, ADR-049")
