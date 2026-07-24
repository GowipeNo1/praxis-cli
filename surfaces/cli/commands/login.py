"""praxis login — Establish identity for this device via GitHub OAuth.

All logins must be authenticated via GitHub Device Flow. No local bypass is permitted.
"""
from __future__ import annotations
from typing import Optional

import typer
import datetime

from surfaces.cli.contracts.identity_contract import WorkspaceType

app = typer.Typer(name="login", help="Set up your Praxis identity.")


@app.callback(invoke_without_command=True)
def login(
    ctx: typer.Context,
    github: bool = typer.Option(
        True, "--github", help="Link your GitHub account via the Praxis GitHub App (Device Flow)"
    ),
    remote: Optional[str] = typer.Option(
        None, "--remote", help="Log in to a Praxis cloud gateway (ADR-0007): GitHub device flow "
                               "-> session token -> provisioned workspace, persisted to ~/.praxis/cloud.json.",
    ),
    workspace: Optional[str] = typer.Option(
        None, "--workspace", "-w", help="Workspace name to provision with --remote (default: personal).",
    ),
    brain_access: bool = typer.Option(
        False, "--brain-access",
        help="[Deprecated] Brain push/pull access is now included in `praxis login` automatically.",
        hidden=True,
    ),
) -> None:
    """Authenticate with Praxis via GitHub.

    Uses the GitHub Device Flow with the praxis-brain-host GitHub App.
    A single login grants both your identity and push access to your
    Company Brain repo — no extra steps required.

    Example:
      praxis login
    """
    if remote:
        # Cloud gateway login (ADR-0007) — a self-contained device-flow handshake
        # that persists a session, independent of the local-identity path below.
        _gateway_login(remote, workspace)
        return

    container = ctx.obj
    data_dir = getattr(container.context, "workspace_dir", None)
    if data_dir is None:
        from surfaces.cli.core.paths import get_workspace_dir
        data_dir = get_workspace_dir()

    from surfaces.cli.services.identity_service import IdentityService
    from surfaces.cli.core.errors import IdentityError

    svc = IdentityService(data_dir)

    if brain_access:
        typer.echo("")
        typer.echo("ℹ  Brain-repo access is now included in `praxis login` automatically.")
        typer.echo("   Re-run `praxis login` if you need to refresh your credentials.")
        typer.echo("")
        return

    # Check if already logged in
    if svc.exists():
        identity = svc.load()
        typer.echo("")
        typer.echo(f"✓ Already logged in as {identity.display_name} ({identity.email})")
        typer.echo("")
        return

    # Run GitHub Login & Identity Creation
    _run_github_login_and_create_identity(svc, data_dir)


def _gateway_login(remote_url: str, workspace_name: Optional[str]) -> None:
    """GitHub device flow -> gateway /auth/github (session token) -> /workspace
    (provision) -> persist to ~/.praxis/cloud.json. After this, push/pull/connect
    reach the gateway without re-entering a token (ADR-0007)."""
    from surfaces.cli.services.github_auth import GitHubDeviceFlow
    from surfaces.cli.services import cloud_client
    from surfaces.cli.core.errors import IdentityError

    # Least privilege: the gateway only calls GET /user, so read:user is enough.
    flow = GitHubDeviceFlow(scope="read:user")
    typer.echo("")
    typer.echo(f"Logging in to the Praxis gateway ({remote_url}) via GitHub (device flow)...")
    try:
        info = flow.start()
    except IdentityError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    typer.echo("")
    typer.echo(f"  Open   : {info['verification_uri']}")
    typer.echo(f"  Code   : {info['user_code']}")
    typer.echo("")
    typer.echo("  Waiting for authorization...")
    try:
        token = flow.poll(
            info["device_code"], int(info.get("interval", 5)), int(info.get("expires_in", 900)),
        )
    except IdentityError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    try:
        session = cloud_client.authenticate(remote_url, token)
        workspace_id = cloud_client.provision_workspace(
            remote_url, session["session_token"], workspace_name,
        )
    except cloud_client.CloudError as exc:
        typer.echo(f"Error: gateway rejected login ({exc})", err=True)
        raise typer.Exit(1)

    cloud_client.save_cloud_config({
        "url": remote_url,
        "token": session["session_token"],
        "workspace": workspace_id,
    })

    typer.echo("")
    typer.echo(f"✓ Logged in as @{session['login']} → workspace {workspace_id}")
    typer.echo(f"  Gateway: {remote_url}")
    typer.echo("  push / pull / connect now reach the gateway without re-entering a token.")
    typer.echo("")


def _run_github_login_and_create_identity(svc, data_dir) -> None:
    """GitHub OAuth device flow login. Fetches profile, creates Praxis identity,
    and exchanges the GitHub token for an Praxis cloud session (ADR-054).
    """
    from surfaces.cli.services.github_auth import GitHubDeviceFlow, CredentialsStore, _SCOPE, _BRAIN_CREDENTIALS_KEY
    from surfaces.cli.services.praxis_api_client import PraxisAPIClient
    from surfaces.cli.core.errors import IdentityError, BrainError

    typer.echo("")
    typer.echo("Logging in via GitHub (device flow)...")

    flow = GitHubDeviceFlow()
    try:
        info = flow.start()
    except IdentityError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    typer.echo("")
    typer.echo(f"  Open   : {info['verification_uri']}")
    typer.echo(f"  Code   : {info['user_code']}")
    typer.echo("")
    typer.echo("  Waiting for authorization...")

    try:
        token = flow.poll(
            info["device_code"],
            int(info.get("interval", 5)),
            int(info.get("expires_in", 900)),
        )
        user = flow.fetch_user(token)
    except IdentityError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    username = user.get("login", "")
    name = user.get("name") or username
    email = user.get("email") or f"{username}@users.noreply.github.com"
    company = user.get("company")

    # Save GitHub App User-to-Server token as both identity AND brain-access.
    # The GitHub App (praxis-brain-host) has contents:write on praxis-ai, so
    # this single token is sufficient for `praxis push` — no --brain-access step.
    creds = CredentialsStore(data_dir)
    payload = {
        "access_token": token,
        "token_type": "bearer",
        "scope": _SCOPE,
        "username": username,
    }
    creds.save("github", payload)
    creds.save(_BRAIN_CREDENTIALS_KEY, payload)  # enables praxis push immediately


    ws_type = WorkspaceType.ORGANIZATION if company else WorkspaceType.INDIVIDUAL

    try:
        identity = svc.create(
            name=name,
            email=email,
            organization=company,
            workspace_type=ws_type,
        )
        svc.link_provider("github", {
            "username": username,
            "linked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        })
    except IdentityError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    # Exchange GitHub token for an Praxis cloud session (ADR-054).
    # The backend validates the token, resolves/creates the workspace,
    # and returns a session_token scoped to that workspace.
    api_client = PraxisAPIClient(data_dir)
    praxis_session = None
    try:
        praxis_session = api_client.auth_github(token)
    except BrainError:
        # Backend not yet live — login still succeeds locally, push falls
        # back to legacy git path until backend is deployed.
        pass

    typer.echo("")
    typer.echo(f"✓ Logged in as @{username}")
    typer.echo(f"  Name:       {identity.name}")
    typer.echo(f"  Email:      {identity.email}")
    if praxis_session:
        typer.echo(f"  Workspace:  {praxis_session.workspace_id}")
        typer.echo(f"  API:        {praxis_session.api_url}")
    else:
        typer.echo("  Cloud:      not connected (backend not yet live — local mode)")
    typer.echo("")

    # ── Interactive Onboarding (Organization-Centric Redesign) ────────────────
    import sys
    import os
    import re
    is_testing = "PYTEST_CURRENT_TEST" in os.environ or os.environ.get("PRAXIS_TESTING") == "1"

    if sys.stdin.isatty() and not is_testing:
        typer.echo("Welcome to Praxis")
        typer.echo("")
        typer.echo("What would you like to create?")
        typer.echo("  1. Personal Company Brain")
        typer.echo("  2. Organization Company Brain")
        typer.echo("")
        choice = typer.prompt("Select option [1-2]", type=int, default=1)

        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.core.config import ConfigRepository

        # workspaces are stored at ~/.praxis/workspaces
        ws_repo = WorkspaceRepository(data_dir.parent / "workspaces")
        config_provider = ConfigRepository()
        ws_svc = WorkspaceService(config_provider, ws_repo)

        if choice == 2:
            default_org = company or "acme"
            ws_input = typer.prompt("Enter your Organization Name", default=default_org)
            normalized = re.sub(r'[^a-zA-Z0-9_-]', '-', ws_input.replace(' ', '-'))
            normalized = re.sub(r'-+', '-', normalized).strip('-').lower()
            if not normalized:
                normalized = "acme"
            
            github_org = typer.prompt("Enter your GitHub Organization", default=normalized)
            scope = "org"
            org_name = github_org
        else:
            default_ws = username or name.split()[0]
            ws_input = typer.prompt("Enter your name for the Personal Brain", default=default_ws)
            normalized = re.sub(r'[^a-zA-Z0-9_-]', '-', ws_input.replace(' ', '-'))
            normalized = re.sub(r'-+', '-', normalized).strip('-').lower()
            if not normalized:
                normalized = "personal"
            scope = "personal"
            org_name = None

        try:
            ws_svc.create_workspace(normalized, org=org_name, scope=scope)
            ws_svc.use_workspace(normalized)
            typer.echo("")
            typer.echo(f"✓ Created and activated workspace: {normalized}")
            typer.echo("")
        except Exception as ws_err:
            try:
                ws_svc.use_workspace(normalized)
                typer.echo("")
                typer.echo(f"✓ Activated existing workspace: {normalized}")
                typer.echo("")
            except Exception:
                typer.echo("")
                typer.echo(f"⚠ Could not create/activate workspace '{normalized}': {ws_err}")
                typer.echo("")



def _link_github(svc, data_dir) -> None:
    """Fallback linking method for backward compatibility."""
    from surfaces.cli.services.github_auth import link_github
    from surfaces.cli.core.errors import IdentityError

    if not svc.exists():
        typer.echo("")
        typer.echo("Set up your local identity first: `praxis login`")
        typer.echo("")
        raise typer.Exit(1)

    identity = svc.load()
    if identity.has_provider("github"):
        gh = identity.providers["github"]
        typer.echo("")
        typer.echo(f"✓ GitHub already linked as @{gh.get('username', '?')}")
        typer.echo("")
        return

    typer.echo("")
    typer.echo("Linking GitHub (scope: read:user — no repository access).")
    try:
        metadata = link_github(data_dir, echo=typer.echo)
    except IdentityError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    svc.link_provider("github", metadata)
    typer.echo("")
    typer.echo(f"✓ GitHub linked as @{metadata['username']}")
    typer.echo("")


def _link_brain_access(svc, data_dir) -> None:
    """Run the GitHub device flow with `repo` scope, for brain push/pull only."""
    from surfaces.cli.services.github_auth import link_github_brain_access, get_brain_access_token
    from surfaces.cli.core.errors import IdentityError

    if not svc.exists():
        typer.echo("")
        typer.echo("Set up your local identity first: `praxis login`")
        typer.echo("")
        raise typer.Exit(1)

    if get_brain_access_token(data_dir):
        typer.echo("")
        typer.echo("✓ Brain-repo access already granted.")
        typer.echo("")
        return

    typer.echo("")
    typer.echo("Granting brain-repo push/pull access (scope: repo).")
    typer.echo("This is separate from your identity link and only used for")
    typer.echo("`praxis push`/`praxis pull` against your Company Brain repo.")
    try:
        metadata = link_github_brain_access(data_dir, echo=typer.echo)
    except IdentityError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    typer.echo("")
    typer.echo(f"✓ Brain-repo access granted as @{metadata['username']}")
    typer.echo("")
