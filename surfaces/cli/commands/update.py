import sys

import typer

from surfaces.cli.core.console import console_ui
from surfaces.cli.services.update_service import UpdateService, current_version, parse_version

app = typer.Typer(help="Update Praxis CLI.")

_MANUAL = "pip install --upgrade --extra-index-url https://eldrion.in/dist/simple/ praxis-cli"


@app.callback(invoke_without_command=True)
def update(
    check: bool = typer.Option(False, "--check", help="Only check for a newer version; don't install."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Upgrade without the confirmation prompt."),
) -> None:
    """Check for a newer Praxis CLI version and upgrade it in place."""
    console_ui.console.print("\n[bold]Checking for Updates[/bold]\n")
    service = UpdateService()
    cur = current_version()

    with console_ui.status("Contacting the release index…"):
        latest = service.fetch_latest_version()

    if not latest or parse_version(latest) <= parse_version(cur):
        console_ui.success(f"Praxis is up to date (Version {cur})")
        return

    console_ui.console.print(f"Update available: [bold]v{cur}[/bold] → [bold green]v{latest}[/bold green]\n")

    # --check, or a non-interactive shell without --yes: don't silently mutate the
    # environment — show the exact command instead.
    if check or not (yes or sys.stdin.isatty()):
        console_ui.info("Install it with `praxis update --yes`, or manually:")
        console_ui.console.print(f"  {_MANUAL}")
        return

    if not yes and not typer.confirm(f"Upgrade to v{latest} now?", default=True):
        console_ui.info(f"Not upgraded. Run `praxis update --yes`, or:  {_MANUAL}")
        return

    with console_ui.status(f"Upgrading to v{latest}…"):
        ok, detail = service.perform_upgrade()

    if ok:
        console_ui.success(f"Upgraded to v{latest}. Restart praxis to load the new version.")
    else:
        console_ui.error(f"Upgrade failed: {detail}")
        console_ui.console.print(f"  Try manually:  {_MANUAL}")
        raise typer.Exit(1)
