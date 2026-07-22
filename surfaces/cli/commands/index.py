"""CLI adapter for praxis index <subcommand>."""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Manage and build structural search indexes.")


@app.command(name="build")
def build(
    repo: str = typer.Argument(..., help="Repository name to index."),
    force: bool = typer.Option(False, "--force", "-f", help="Force complete rebuild."),
):
    """Compile structured indexes (Vector, Keyword, Symbol, Metadata)."""
    console = container.context.console
    svc = container.get_index_service()

    console.console.print(f"\n[bold]Building indexes for:[/bold] {repo}\n")
    summaries, built = svc.build_index(repo, force=force)

    if not built:
        console.console.print("  [yellow]Skipped (no changes detected)[/yellow]")
    else:
        console.success("Index compilation complete:")
        for k, v in summaries.items():
            console.console.print(f"  [bold]{k:<10}[/bold] {v}")


@app.command(name="list")
def list_indexes():
    """List index status for all registered repositories."""
    console = container.context.console
    svc = container.get_index_service()

    statuses = svc.get_index_status()
    console.console.print("\n[bold]Index Status[/bold]\n")
    for s in statuses:
        status_str = "[green]indexed[/green]" if s["indexed"] else "[red]missing[/red]"
        console.console.print(f"  [bold]{s['name']:<15}[/bold] {status_str}")


@app.command(name="stats")
def stats(
    repo: str = typer.Argument(..., help="Repository name."),
):
    """Show details from the index manifest and compile report."""
    console = container.context.console
    svc = container.get_index_service()

    manifest = svc.get_manifest(repo)
    console.console.print(f"\n[bold]Index Manifest: {repo}[/bold]")
    console.console.print(f"  [bold]Schema Version:[/bold]   {manifest.schema_version}")
    console.console.print(f"  [bold]Compiler Version:[/bold] {manifest.compiler_version}")
    console.console.print(f"  [bold]Compiled At:[/bold]      {manifest.compiled_at}")
    console.console.print(f"  [bold]Duration:[/bold]         {manifest.duration_ms} ms")
    console.console.print(f"  [bold]Statistics:[/bold]       {manifest.statistics}")


@app.command(name="show")
def show(
    repo: str = typer.Argument(..., help="Repository name."),
    index_name: str = typer.Argument(..., help="Index name (vector, keyword, symbol, metadata)."),
    query: str = typer.Argument(..., help="Query string to search the index."),
):
    """Query a specific index directly for debugging."""
    console = container.context.console
    manager = container.get_index_service()._manager
    
    provider = manager.get(index_name)
    results = provider.search(repo, query)
    
    console.console.print(f"\n[bold magenta]Search Results: {index_name} ({len(results)} matches)[/bold magenta]")
    for r in results[:10]:
        console.console.print(f"  {r}")
    if len(results) > 10:
        console.console.print(f"  ... and {len(results) - 10} more")


@app.command(name="refresh")
def refresh(
    repo: str = typer.Argument(..., help="Repository name to refresh."),
):
    """Re-compile all indexes from the current Knowledge IR."""
    console = container.context.console
    svc = container.get_index_service()

    console.console.print(f"\n[bold]Refreshing indexes for:[/bold] {repo}\n")
    summaries = svc.refresh_index(repo)
    console.success("Refreshed — all indexes rebuilt:")
    for k, v in summaries.items():
        console.console.print(f"  [bold]{k:<10}[/bold] {v}")
