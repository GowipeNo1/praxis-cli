"""praxis logout — Remove the local identity from this device."""
from __future__ import annotations

import typer

app = typer.Typer(name="logout", help="Remove your identity from this device.")


@app.callback(invoke_without_command=True)
def logout(
    ctx: typer.Context,
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation"),
) -> None:
    """Remove your Praxis identity from this device.

    Your workspace data and Company Brain are NOT deleted.
    Only the profile.json (name, email, device_id) is removed.
    """
    container = ctx.obj
    data_dir = getattr(container.context, "workspace_dir", None)
    if data_dir is None:
        from surfaces.cli.core.paths import get_workspace_dir
        data_dir = get_workspace_dir()

    from surfaces.cli.services.identity_service import IdentityService
    from surfaces.cli.core.errors import IdentityNotFoundError

    svc = IdentityService(data_dir)

    if not svc.exists():
        typer.echo("Not logged in. Nothing to do.")
        return

    identity = svc.load()

    if not yes:
        confirmed = typer.confirm(
            f"Log out {identity.display_name} ({identity.email})?",
            default=True,
        )
        if not confirmed:
            typer.echo("Aborted.")
            raise typer.Exit(0)

    svc.clear()
    typer.echo("")
    typer.echo(f"✓ Logged out ({identity.email})")
    typer.echo("  Your workspace data and Company Brain are preserved.")
    typer.echo("  Run `praxis login` to set up a new identity.")
    typer.echo("")
