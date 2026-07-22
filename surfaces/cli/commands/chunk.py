"""CLI adapter for praxis chunk <subcommand>."""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Build and inspect Chunk IR from Document IR.")


@app.command(name="build")
def build(
    repo: str = typer.Argument(..., help="Repository name to build chunks for."),
):
    """Convert all Document IR in a repository into deterministic Chunks."""
    console = container.context.console
    svc = container.get_chunk_service()
    
    console.console.print(f"\n[bold]Building chunks for:[/bold] {repo}\n")
    chunks = svc.build_repository(repo)
    console.success(f"Built {len(chunks)} chunks successfully")
    
    if chunks:
        # Show chunk stats
        console.console.print(f"  [bold]Average chunk size:[/bold] {sum(len(c.text) for c in chunks)//len(chunks):,} chars")


@app.command(name="list")
def list_chunks(
    repo: str = typer.Argument(..., help="Repository name."),
    limit: int = typer.Option(20, "--limit", "-l"),
):
    """List chunks generated for a repository."""
    console = container.context.console
    svc = container.get_chunk_service()
    
    chunks = svc.list_chunks(repo)
    console.console.print(f"\n[bold]Chunks: {repo}[/bold] ({len(chunks)} total)\n")
    for c in chunks[:limit]:
        console.console.print(
            f"  [dim]#{c.index:<3}[/dim]  "
            f"[bold]{c.language:<12}[/bold]  "
            f"lines {c.start_line:>3}-{c.end_line:<3}  {c.path}"
        )
    if len(chunks) > limit:
        console.console.print(f"  [dim]... and {len(chunks) - limit} more[/dim]")


@app.command(name="show")
def show(
    repo: str = typer.Argument(..., help="Repository name."),
    chunk_id: str = typer.Argument(..., help="Specific Chunk ID to show details for."),
):
    """Display the full content and metadata of a specific chunk."""
    console = container.context.console
    svc = container.get_chunk_service()
    
    chunks = svc.list_chunks(repo)
    target = next((c for c in chunks if c.id == chunk_id), None)
    
    if not target:
        console.error(f"Chunk with ID \'{chunk_id}\' not found in repository \'{repo}\'.")
        return
        
    console.console.print(f"\n[bold magenta]Chunk: {target.id}[/bold magenta]")
    console.console.print(f"  [bold]Parent Doc:[/bold]  {target.document_id}")
    console.console.print(f"  [bold]File Path:[/bold]   {target.path}")
    console.console.print(f"  [bold]Language:[/bold]    {target.language}")
    console.console.print(f"  [bold]Line Range:[/bold]  {target.start_line} - {target.end_line}")
    console.console.print(f"  [bold]Checksum:[/bold]    {target.checksum}")
    console.console.print(f"  [bold]Metadata:[/bold]    {target.metadata}")
    console.console.print(f"\n  [bold]Chunk Text[/bold]:")
    console.console.print(f"  ----------------------------------------")
    for line in target.text.splitlines():
        console.console.print(f"  {line}")
    console.console.print(f"  ----------------------------------------")


@app.command(name="refresh")
def refresh(
    repo: str = typer.Argument(..., help="Repository name."),
):
    """Force rebuild chunks from current Document IR."""
    console = container.context.console
    svc = container.get_chunk_service()
    
    console.console.print(f"\n[bold]Refreshing chunks for:[/bold] {repo}\n")
    chunks = svc.refresh_repository(repo)
    console.success(f"Refreshed — {len(chunks)} chunks rebuilt")
