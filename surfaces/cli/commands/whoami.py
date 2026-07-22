"""praxis whoami — Show the current local identity."""
from __future__ import annotations
import json

import typer

app = typer.Typer(name="whoami", help="Show your current Praxis identity.")


@app.callback(invoke_without_command=True)
def whoami(
    ctx: typer.Context,
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Show your current Praxis identity."""
    container = ctx.obj
    data_dir = getattr(container.context, "workspace_dir", None)
    if data_dir is None:
        from surfaces.cli.core.paths import get_workspace_dir
        data_dir = get_workspace_dir()

    from surfaces.cli.services.identity_service import IdentityService
    from surfaces.cli.core.errors import IdentityNotFoundError

    svc = IdentityService(data_dir)

    if not svc.exists():
        if json_out:
            typer.echo(json.dumps({"logged_in": False}))
        else:
            typer.echo("Not logged in. Run `praxis login` to set up your identity.")
        return

    identity = svc.load()

    if json_out:
        d = identity.to_dict()
        d["logged_in"] = True
        # Mask sensitive fields
        if d.get("cloud_token"):
            d["cloud_token"] = "***"
        typer.echo(json.dumps(d, indent=2))
        return

    # ── Formatted output ──────────────────────────────────────────────────────
    typer.echo("")
    cloud_status = "✓ Cloud linked" if identity.is_cloud_linked else "○ Local only"

    typer.echo(f"  {identity.display_name}")
    typer.echo(f"  {identity.email}")
    typer.echo("")
    typer.echo(f"  Type       : {identity.workspace_type.value}")
    typer.echo(f"  Device ID  : {identity.device_id[:8]}...")
    typer.echo(f"  Cloud      : {cloud_status}")
    if identity.has_provider("github"):
        gh_user = identity.providers["github"].get("username", "?")
        typer.echo(f"  GitHub     : ✓ @{gh_user}")
    else:
        typer.echo("  GitHub     : ○ Not linked (praxis login --github)")
    typer.echo(f"  Created    : {identity.created_at[:10]}")
    typer.echo("")
