import logging
import typer
from surfaces.cli.core.console import console_ui
from surfaces.cli.core.config import ConfigRepository
from surfaces.cli.core.paths import get_config_path, get_log_dir, get_cache_dir, get_workspace_dir
from surfaces.cli.core.context import ApplicationContext
from surfaces.cli.core.container import Container
from surfaces.cli.core.logger import setup_logger
from surfaces.cli.core.registry import load_commands

# Initialize context and container
config_repo = ConfigRepository()
logger = logging.getLogger("praxis")

app_context = ApplicationContext(
    console=console_ui,
    logger=logger,
    config_provider=config_repo,
    config_path=get_config_path(),
    log_dir=get_log_dir(),
    cache_dir=get_cache_dir(),
    workspace_dir=get_workspace_dir(),
)

container = Container(app_context)

app = typer.Typer(
    help=(
        "Praxis — compile your repos into a Company Brain any AI agent uses through MCP.\n\n"
        "  praxis login     Set up your identity\n"
        "  praxis repo add  Register a repository\n"
        "  praxis build     Compile the Company Brain artifact\n"
        "  praxis push      Host it in your Company Brain repo\n"
        "  praxis connect   Wire it into Claude Code / Cursor / etc.\n"
        "  praxis status    Show Company Brain health\n"
        "  praxis doctor    Diagnose and fix issues\n"
        "  praxis debug     Internal pipeline commands (power users)\n"
    ),
    no_args_is_help=False,
    add_completion=False
)

# Load configuration and setup logging before routing commands
try:
    log_level = app_context.config_provider.load().get("logging_level", "INFO")
    setup_logger(log_level)
except Exception as e:
    # Fallback log setup
    import logging
    logging.basicConfig(level=logging.ERROR)

@app.callback(invoke_without_command=True)
def main_callback(ctx: typer.Context):
    """Praxis CLI Entry callback."""
    # Expose the container to every subcommand via ctx.obj (Click propagates
    # this to child contexts). Many commands read `ctx.obj`; without this they
    # get None and crash on first attribute access.
    ctx.obj = container
    if ctx.invoked_subcommand is None:
        app_context.console.print_banner()
        import os
        import sys
        is_testing = "PYTEST_CURRENT_TEST" in os.environ or os.environ.get("PRAXIS_TESTING") == "1"
        if sys.stdin.isatty() and not is_testing:
            from surfaces.cli.core.repl import start_repl
            start_repl(ctx)

# Load commands dynamically
load_commands(app)
