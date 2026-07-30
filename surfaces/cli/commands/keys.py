"""praxis keys — the security keys allowed to certify skills (ADR-0018).

    praxis keys register   enrol a FIDO2 key for this workspace (one touch)
    praxis keys list       show what is enrolled

Registration is a governance act, kept separate from using the key: enrolling
says "this authenticator may certify here", and `praxis skills approve
--hardware-key` is what actually signs. `praxis skills verify` checks assertions
against this registry.
"""
from __future__ import annotations

import datetime
from typing import Optional

import typer

from praxis.brain.hardware_signing import load_registry, register_credential

from surfaces.cli.commands.skills import hardware_registry_path

app = typer.Typer(help="Security keys allowed to certify skills (ADR-0018).")


@app.callback(invoke_without_command=True)
def keys_default(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        list_cmd()


def _approver(ctx: typer.Context) -> Optional[str]:
    """`Name <email>` of the local profile, or None — the same identity ADR-0009
    stamps. Recorded so the registry says who enrolled which key."""
    from surfaces.cli.commands.skills import _load_identity

    identity = _load_identity(ctx)
    return f"{identity.name} <{identity.email}>" if identity else None


@app.command("register")
def register_cmd(
    ctx: typer.Context,
    label: str = typer.Option(..., "--label", help="How this key is named in the registry."),
) -> None:
    """Enrol a FIDO2 security key. Touch it once when prompted."""
    from surfaces.cli.services.hardware_key import NoAuthenticatorError, register

    who = _approver(ctx)
    typer.echo("touch your security key to enrol it…")
    try:
        credential_id, public_key = register(label, who or label)
    except NoAuthenticatorError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1)

    path = hardware_registry_path()
    cid = register_credential(
        path,
        credential_id=credential_id,
        public_key=public_key,
        label=label,
        registered_by=who,
        registered_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    )
    typer.echo(f"registered {label} ({cid[:12]}…) -> {path}")
    typer.echo("  Next: praxis skills approve <name> --hardware-key")


@app.command("list")
def list_cmd() -> None:
    """Show the security keys enrolled for this workspace."""
    path = hardware_registry_path()
    registry = load_registry(path)
    typer.echo(f"registry: {path}")
    if not registry:
        typer.echo("no security keys registered")
        typer.echo("  Certification currently rests on the local profile alone (ADR-0009).")
        typer.echo("  Raise that bar:  praxis keys register --label \"my yubikey\"")
        return
    for cid, entry in registry.items():
        typer.echo(f"  {entry.get('label') or '(unlabelled)'}  {cid[:12]}…")
        if entry.get("registeredBy"):
            when = str(entry.get("registeredAt") or "?")[:10]
            typer.echo(f"    — enrolled by {entry['registeredBy']} on {when}")
