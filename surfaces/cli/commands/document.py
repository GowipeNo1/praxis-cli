"""CLI adapter for praxis document <subcommand>."""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Build and inspect Document IR from scan manifests.")


@app.command(name="build")
def build(
    repo: str = typer.Argument(..., help="Repository name to build documents for."),
):
    """Parse all files in the scan manifest and produce Document IR."""
    console = container.context.console
    svc = container.get_document_service()
    console.console.print(f"\n[bold]Building documents for:[/bold] {repo}\n")
    docs = svc.build_repository(repo)
    console.success(f"Built {len(docs)} documents")
    langs = {}
    for d in docs:
        langs[d.language] = langs.get(d.language, 0) + 1
    if langs:
        top = sorted(langs.items(), key=lambda x: -x[1])[:5]
        console.console.print(
            "  [bold]Languages:[/bold] " + ", ".join(f"{l} ({n})" for l, n in top)
        )


@app.command(name="list")
def list_docs(
    repo: str = typer.Argument(..., help="Repository name to list documents for."),
    limit: int = typer.Option(30, "--limit", "-l"),
):
    """List all documents in the built IR for a repository."""
    console = container.context.console
    svc = container.get_document_service()
    docs = svc.list_documents(repo)
    console.console.print(f"\n[bold]Documents: {repo}[/bold] ({len(docs)} total)\n")
    for d in docs[:limit]:
        console.console.print(
            f"  [dim]{d.parser:<10}[/dim]  [bold]{d.language:<12}[/bold]  {d.path}"
        )
    if len(docs) > limit:
        console.console.print(f"  [dim]... and {len(docs) - limit} more[/dim]")


@app.command(name="show")
def show(
    repo: str = typer.Argument(..., help="Repository name."),
    path: str = typer.Argument(..., help="File path relative to repository root."),
):
    """Display full metadata for a specific document."""
    console = container.context.console
    svc = container.get_document_service()
    doc = svc.show_document(repo, path)
    console.console.print(f"\n[bold magenta]Document: {doc.path}[/bold magenta]")
    console.console.print(f"  [bold]ID:[/bold]        {doc.id}")
    console.console.print(f"  [bold]Language:[/bold]  {doc.language}")
    console.console.print(f"  [bold]Parser:[/bold]    {doc.parser}")
    console.console.print(f"  [bold]Encoding:[/bold]  {doc.encoding}")
    console.console.print(f"  [bold]MIME:[/bold]      {doc.mime_type}")
    console.console.print(f"  [bold]Size:[/bold]      {doc.size:,} bytes")
    console.console.print(f"  [bold]Checksum:[/bold]  {doc.checksum[:16]}...")
    console.console.print(f"  [bold]Metadata:[/bold]  {doc.metadata}")
    console.console.print(f"\n  [bold]Preview[/bold] (first 200 chars):")
    console.console.print(f"  {doc.text[:200]!r}")


@app.command(name="refresh")
def refresh(
    repo: str = typer.Argument(..., help="Repository name to refresh documents for."),
):
    """Re-build Document IR from the current scan manifest."""
    console = container.context.console
    svc = container.get_document_service()
    console.console.print(f"\n[bold]Refreshing documents for:[/bold] {repo}\n")
    docs = svc.refresh_repository(repo)
    console.success(f"Refreshed — {len(docs)} documents rebuilt")
