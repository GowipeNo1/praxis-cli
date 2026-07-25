"""praxis init — Initialize a Company Brain for this project."""
from __future__ import annotations
import os
import sys
from pathlib import Path

import typer

from surfaces.cli.app import container
from surfaces.cli.core.console import console_ui

app = typer.Typer(name="init", help="Initialize a Company Brain for this project.")


@app.callback(invoke_without_command=True)
def init(
    ctx: typer.Context,
    path: str = typer.Option(".", "--path", "-p", help="Project root to initialize"),
    connector: str = typer.Option(
        "local", "--connector", "-c", help="Default connector (local | claude | openai | gemini)"
    ),
    force: bool = typer.Option(False, "--force", "-f", help="Reinitialize if already exists"),
) -> None:
    """Initialize a Company Brain for this project in 30 seconds.

    Creates .praxis/config.toml and scans the workspace for an initial
    inventory of files that will be compiled on the next `praxis sync`.
    """
    project_root = Path(path).resolve()
    
    # Protective check for system/root paths
    forbidden_roots = ["C:\\Windows", "C:\\Windows\\System32", "C:\\Program Files", "C:\\Program Files (x86)", "/etc", "/usr", "/sys", "/proc"]
    is_forbidden = any(str(project_root).lower().startswith(forbidden.lower()) for forbidden in forbidden_roots)
    if is_forbidden or project_root.parent == project_root:
        typer.echo("")
        typer.echo("✗ Error: Cannot initialize Praxis inside a system directory or root drive.")
        typer.echo("  Please navigate to your project folder (e.g. `cd F:\\Desktop\\my-project`) and run `praxis init` again.")
        typer.echo("")
        raise typer.Exit(1)

    praxis_dir  = project_root / ".praxis"
    config_path  = praxis_dir / "config.toml"

    if config_path.exists() and not force:
        typer.echo(f"✓ Already initialized at {praxis_dir}")
        typer.echo("  Use --force to reinitialize.")
        return

    # Create directory
    try:
        praxis_dir.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        typer.echo("")
        typer.echo("✗ Error: Permission denied. Cannot write inside this directory.")
        typer.echo("  Please navigate to a user-writable project folder and run `praxis init` again.")
        typer.echo("")
        raise typer.Exit(1)

    # Count files for the welcome summary
    file_counts: dict = {}
    ext_labels = {
        ".py": "Python",
        ".ts": "TypeScript",
        ".js": "JavaScript",
        ".md": "Markdown",
        ".yaml": "YAML",
        ".yml": "YAML",
        ".json": "JSON",
        ".go": "Go",
        ".rs": "Rust",
    }
    try:
        with console_ui.status("Scanning project files…"):
            for f in project_root.rglob("*"):
                if f.is_file() and ".git" not in f.parts and ".praxis" not in f.parts:
                    label = ext_labels.get(f.suffix.lower(), "Other")
                    file_counts[label] = file_counts.get(label, 0) + 1
    except PermissionError:
        pass

    total_files = sum(file_counts.values())

    # Get active workspace from WorkspaceService
    try:
        ws_service = container.get_workspace_service()
        active_ws = ws_service.get_active_workspace()
    except Exception:
        active_ws = "default"

    # Write minimal TOML config
    config_content = (
        f"[praxis]\n"
        f"workspace = \"{active_ws}\"\n"
        f"default_connector = \"{connector}\"\n"
        f"repository_path = \".\"\n"
        f"confidence_threshold = 0.5\n"
        f"enable_routing = true\n"
    )
    config_path.write_text(config_content, encoding="utf-8")

    # Output
    typer.echo("")
    typer.echo("✓ Praxis initialized")
    typer.echo(f"  Location  : {praxis_dir}")
    typer.echo(f"  Connector : {connector}")
    typer.echo(f"  Workspace : {active_ws}")
    typer.echo("")

    # Auto-discover and register repositories recursively
    try:
        repo_service = container.get_repository_service()
        with console_ui.status("Discovering repositories…"):
            added_repos = repo_service.discover_and_register_repositories(str(project_root))
        if added_repos:
            typer.echo(f"  Registered {len(added_repos)} repository/repositories to workspace '{active_ws}':")
            for r in added_repos:
                typer.echo(f"    - {r.name} ({r.path})")
            typer.echo("")
    except Exception:
        pass

    if file_counts:
        top = sorted(file_counts.items(), key=lambda x: -x[1])[:5]
        parts = ", ".join(f"{count} {label}" for label, count in top)
        typer.echo(f"  Found     : {total_files} files ({parts})")
        typer.echo("")

    typer.echo("  Next:")
    typer.echo("    praxis sync      — compile your Company Brain")
    typer.echo("    praxis ask \"....\" — ask a question")
    typer.echo("    praxis status    — check Company Brain health")
    typer.echo("")

