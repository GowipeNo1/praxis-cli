"""
CLI adapter for praxis scan <subcommand>.
Delegates entirely to ScannerService via Container.
"""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Scan registered repositories and build file inventories.")


@app.command(name="repository")
def scan_repository(
    repo: str = typer.Argument(..., help="Registered repository name to scan."),
):
    """Scan a single registered repository and write its scan manifest."""
    console = container.context.console
    service = container.get_scanner_service()

    console.console.print(f"\n[bold]Scanning repository:[/bold] {repo}\n")
    manifest = service.scan_repository(repo)
    console.success(f"Scan complete — {manifest.total_files} files indexed")
    console.console.print(f"  [bold]Total size:[/bold]   {manifest.total_size:,} bytes")
    if manifest.languages:
        top = sorted(manifest.languages.items(), key=lambda x: -x[1])[:5]
        console.console.print(
            "  [bold]Languages:[/bold]    "
            + ", ".join(f"{lang} ({n})" for lang, n in top)
        )


@app.command(name="workspace")
def scan_workspace():
    """Scan all enabled repositories in the active workspace."""
    console = container.context.console
    service = container.get_scanner_service()

    console.console.print("\n[bold]Scanning workspace repositories...[/bold]\n")
    results = service.scan_workspace()
    if not results:
        console.warning("No enabled repositories to scan.")
        return
    for name, manifest in results.items():
        console.console.print(
            f"  [bold green]✓[/bold green] {name:<20} "
            f"{manifest.total_files:>5} files   {manifest.total_size:>10,} bytes"
        )
    console.success(f"Scanned {len(results)} repositor{'y' if len(results)==1 else 'ies'}.")


@app.command(name="status")
def scan_status():
    """Show scan status for all registered repositories."""
    console = container.context.console
    service = container.get_scanner_service()

    statuses = service.get_scan_status()
    console.console.print("\n[bold]Scan Status[/bold]\n")
    if not statuses:
        console.console.print("  [dim]No repositories registered.[/dim]")
        return
    for s in statuses:
        icon = "[bold green]✓[/bold green]" if s["scanned"] else "[dim]○[/dim]"
        label = f"[bold]{s['name']}[/bold]"
        detail = f"  {s['files']} files  {s['generated_at']}" if s.get("files") else "  not scanned"
        console.console.print(f"  {icon} {label}{detail}")


@app.command(name="show")
def scan_show(
    repo: str = typer.Argument(..., help="Repository name to show manifest for."),
    limit: int = typer.Option(20, "--limit", "-l", help="Max files to display."),
):
    """Display the stored scan manifest for a repository."""
    console = container.context.console
    service = container.get_scanner_service()

    manifest = service.load_manifest(repo)
    console.console.print(f"\n[bold magenta]Manifest: {manifest.repository}[/bold magenta]")
    console.console.print(f"  [bold]Scan version:[/bold] {manifest.scan_version}")
    console.console.print(f"  [bold]Generated:[/bold]    {manifest.generated_at}")
    console.console.print(f"  [bold]Total files:[/bold]  {manifest.total_files}")
    console.console.print(f"  [bold]Total size:[/bold]   {manifest.total_size:,} bytes")

    if manifest.languages:
        console.console.print("  [bold]Languages:[/bold]")
        for lang, count in sorted(manifest.languages.items(), key=lambda x: -x[1]):
            console.console.print(f"    {lang:<15} {count}")

    console.console.print(f"\n  [bold]Files[/bold] (first {limit}):")
    for fc in manifest.files[:limit]:
        console.console.print(f"    [dim]{fc.language:<12}[/dim]  {fc.path}")
    if manifest.total_files > limit:
        console.console.print(
            f"    [dim]... and {manifest.total_files - limit} more[/dim]"
        )
