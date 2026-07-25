import sys
from typing import Any, List, Optional
from rich.console import Console
from rich.theme import Theme
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table

# Custom premium theme
theme = Theme({
    "info": "cyan",
    "success": "bold green",
    "warning": "bold yellow",
    "error": "bold red",
    "banner": "bold magenta",
    "highlight": "bold blue"
})

class ConsoleUI:
    def __init__(self):
        # soft_wrap: let the terminal fold long lines instead of Rich hard-breaking
        # them mid-word — a written artifact path in `repo list`/`brain export` stays
        # one copy-pasteable token (finding 44).
        self.console = Console(theme=theme, color_system="auto", soft_wrap=True)
        self.error_console = Console(theme=theme, color_system="auto", stderr=True, soft_wrap=True)

    def print_banner(self) -> None:
        from pathlib import Path
        import json
        from surfaces.cli.core.paths import get_workspace_dir, get_workspaces_dir

        # The product is praxis-cli; the version comes from package metadata (the same
        # single source `praxis version` uses). This used to render the donor project's
        # name in ASCII art plus a hardcoded "1.0.0" — the wrong product and a version
        # that was never real. (The rebrand test can't see ASCII art: box-drawing glyphs
        # aren't the literal brand token, which is how this survived.)
        from surfaces.cli.services.update_service import current_version

        banner = """
██████╗ ██████╗  █████╗ ██╗  ██╗██╗███████╗
██╔══██╗██╔══██╗██╔══██╗╚██╗██╔╝██║██╔════╝
██████╔╝██████╔╝███████║ ╚███╔╝ ██║███████╗
██╔═══╝ ██╔══██╗██╔══██║ ██╔██╗ ██║╚════██║
██║     ██║  ██║██║  ██║██╔╝ ██╗██║███████║
╚═╝     ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚══════╝
"""
        self.console.print(banner, style="banner")
        self.console.print("The Organizational Intelligence Platform", style="banner")
        self.console.print(f"Version: {current_version()}\n", style="banner")

        # Dynamic Status Detection for Guided Onboarding Checklist
        home = Path.home()
        profile_path = get_workspace_dir() / "profile.json"
        config_path = Path.cwd() / ".praxis" / "config.toml"
        
        # Resolve active workspace dynamically if possible, else default
        active_ws = "default"
        try:
            from surfaces.cli.core.config import ConfigRepository
            from surfaces.cli.core.workspace import WorkspaceRepository
            from surfaces.cli.services.workspace_service import WorkspaceService
            config_repo = ConfigRepository()
            ws_repo = WorkspaceRepository(get_workspaces_dir())
            ws_service = WorkspaceService(config_repo, ws_repo)
            active_ws = ws_service.get_active_workspace()
        except Exception:
            pass

        from surfaces.cli.app import container
        brain_path = container.get_brain_dir() / "manifest.json"
        claude_mcp = home / ".claude" / "mcp.json"

        is_logged_in = profile_path.exists()
        is_inited = config_path.exists()
        is_built = brain_path.exists()
        is_connected = False
        if claude_mcp.exists():
            try:
                content = json.loads(claude_mcp.read_text(encoding="utf-8"))
                is_connected = "praxis" in content.get("mcpServers", {})
            except Exception:
                pass

        self.console.print("[bold]Welcome to Praxis — Company Brain Runtime[/bold]\n")
        self.console.print("[bold]Getting Started Checklist:[/bold]")

        steps = [
            ("login", "praxis login", "Set up your device identity", is_logged_in),
            ("init", "praxis init", "Initialize project workspace", is_inited),
            ("build", "praxis build", "Compile Company Brain artifact", is_built),
            # Gated on a real push marker, not on is_built — reusing is_built ticked
            # "push" complete the moment you built, before anything was published.
            ("push", "praxis push", "Publish to Company Brain repo",
             (container.get_brain_dir() / ".pushed").exists()),
            ("connect", "praxis connect", "Connect Claude Code / Cursor", is_connected),
        ]

        next_cmd = None
        for step_id, cmd, desc, done in steps:
            icon = "[bold green][✓][/bold green]" if done else "[dim][ ][/dim]"
            self.console.print(f"  {icon} [bold]{cmd:<16}[/bold] {desc}")
            if not done and next_cmd is None:
                next_cmd = cmd

        if next_cmd is None:
            self.console.print("\n[bold green]✓ All setup steps complete! Your AI agents now have Company Brain intelligence.[/bold green]\n")
        else:
            self.console.print(f"\n[bold yellow]Next step:[/bold yellow] Run '[bold]{next_cmd}[/bold]' to proceed.\n")

    def success(self, message: str) -> None:
        self.console.print(f"[success]✓[/success] {message}")

    def warning(self, message: str) -> None:
        self.console.print(f"[warning]⚠[/warning] {message}")

    def error(self, message: str) -> None:
        self.error_console.print(f"[error]✗ Error:[/error] {message}")

    def info(self, message: str) -> None:
        self.console.print(f"[info]i[/info] {message}")

    def status(self, message: str):
        """Animated spinner for long-running, indeterminate work.

        Usage:  with console_ui.status("Scanning…"): <slow work>
        rich degrades to a static line automatically when output isn't a TTY.
        """
        return self.console.status(message, spinner="dots")

    def progress_bar(self) -> Progress:
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=40),
            TaskProgressColumn(),
            console=self.console
        )

    def table(self, headers: List[str], rows: List[List[Any]], title: Optional[str] = None) -> None:
        tbl = Table(title=title, show_header=True, header_style="bold magenta")
        for header in headers:
            tbl.add_column(header)
        for row in rows:
            tbl.add_row(*[str(cell) for cell in row])
        self.console.print(tbl)

console_ui = ConsoleUI()
