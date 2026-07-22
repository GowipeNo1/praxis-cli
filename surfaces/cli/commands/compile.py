"""CLI adapter for praxis compile <subcommand>."""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Compile Chunk IR into structured Knowledge IR.")


@app.command(name="build")
def build(
    repo: str = typer.Argument(..., help="Repository name to compile knowledge for."),
):
    """Compile Chunk IR into entities, claims, and relationships."""
    console = container.context.console
    svc = container.get_compiler_service()

    console.console.print(f"\n[bold]Compiling knowledge for:[/bold] {repo}\n")
    entities, claims, relationships = svc.build_repository(repo)

    console.success(f"Compilation complete:")
    console.console.print(f"  [bold]Entities:[/bold]      {len(entities):>5}")
    console.console.print(f"  [bold]Claims:[/bold]        {len(claims):>5}")
    console.console.print(f"  [bold]Relationships:[/bold] {len(relationships):>5}")


@app.command(name="list")
def list_knowledge(
    repo: str = typer.Argument(..., help="Repository name."),
    limit: int = typer.Option(20, "--limit", "-l"),
):
    """List compiled entities in a repository."""
    console = container.context.console
    svc = container.get_compiler_service()

    entities, _, _ = svc.load_knowledge(repo)
    console.console.print(f"\n[bold]Compiled Entities: {repo}[/bold] ({len(entities)} total)\n")
    for e in entities[:limit]:
        console.console.print(f"  [dim]{e.kind:<12}[/dim]  [bold]{e.name:<25}[/bold]  {e.document}")
    if len(entities) > limit:
        console.console.print(f"  [dim]... and {len(entities) - limit} more[/dim]")


@app.command(name="show")
def show(
    repo: str = typer.Argument(..., help="Repository name."),
    entity_id: str = typer.Argument(..., help="Specific Entity ID to view details for."),
):
    """Display full details of a compiled entity and its evidence."""
    console = container.context.console
    svc = container.get_compiler_service()

    entities, claims, relationships = svc.load_knowledge(repo)
    target = next((e for e in entities if e.id == entity_id), None)
    if not target:
        console.error(f"Entity with ID \'{entity_id}\' not found in repository \'{repo}\'.")
        return

    console.console.print(f"\n[bold magenta]Entity: {target.name}[/bold magenta]")
    console.console.print(f"  [bold]ID:[/bold]          {target.id}")
    console.console.print(f"  [bold]Kind:[/bold]        {target.kind}")
    console.console.print(f"  [bold]File Path:[/bold]   {target.document}")
    console.console.print(f"  [bold]Chunk ID:[/bold]    {target.chunk}")
    console.console.print(f"  [bold]Evidence ID:[/bold] {target.evidence_id}")
    console.console.print(f"  [bold]Metadata:[/bold]    {target.metadata}")


@app.command(name="refresh")
def refresh(
    repo: str = typer.Argument(..., help="Repository name."),
):
    """Re-compile Knowledge IR from current Chunk IR."""
    console = container.context.console
    svc = container.get_compiler_service()

    console.console.print(f"\n[bold]Refreshing knowledge for:[/bold] {repo}\n")
    entities, claims, relationships = svc.refresh_repository(repo)
    console.success(
        f"Refreshed — {len(entities)} entities, {len(claims)} claims, "
        f"{len(relationships)} relationships rebuilt."
    )
