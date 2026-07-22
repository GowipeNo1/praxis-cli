import typer
from surfaces.cli.app import container

app = typer.Typer(help="Manage Praxis configuration.")

@app.command(name="list")
def list_config():
    """List all configuration keys and values."""
    service = container.get_config_service()
    all_cfg = service.list_config()
    console = container.context.console
    console.console.print("\n[bold magenta]Praxis Configuration[/bold magenta]")
    for k, v in all_cfg.items():
        console.console.print(f"  [bold]{k}:[/bold] {v}")

@app.command(name="get")
def get_config(key: str):
    """Retrieve the value of a configuration key."""
    service = container.get_config_service()
    val = service.get_value(key)
    if val is not None:
        container.context.console.console.print(f"{val}")
    else:
        container.context.console.error(f"Key '{key}' not found in configuration.")

@app.command(name="set")
def set_config(key: str, value: str):
    """Set the value of a configuration key."""
    service = container.get_config_service()
    service.set_value(key, value)
    container.context.console.success(f"Set '{key}' to: {value}")


@app.command(name="set-app")
def set_app(
    app_id: str = typer.Option(..., "--app-id", help="GitHub App ID"),
    client_id: str = typer.Option(..., "--client-id", help="GitHub App Client ID"),
    private_key_file: str = typer.Option(..., "--private-key", help="Path to the GitHub App private key PEM file"),
    webhook_secret: str = typer.Option(None, "--webhook-secret", help="GitHub App Webhook Secret"),
):
    """Configure the local GitHub App registration details."""
    from pathlib import Path
    key_path = Path(private_key_file)
    if not key_path.exists():
        container.context.console.error(f"Private key file not found: {private_key_file}")
        raise typer.Exit(code=1)
    try:
        private_key_pem = key_path.read_text(encoding="utf-8")
    except Exception as e:
        container.context.console.error(f"Failed to read private key: {e}")
        raise typer.Exit(code=1)

    app_svc = container.get_github_app_config_service()
    app_svc.save(app_id, client_id, private_key_pem, webhook_secret)
    container.context.console.success("Successfully configured GitHub App credentials!")

