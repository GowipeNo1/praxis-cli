import importlib
import os
import pathlib
import sys
import typer
from typing import Dict, Any

def _internal_only_modules() -> set:
    """Module stems already re-exposed as subgroups under `praxis debug`
    (ADR-048). These must not ALSO appear at the top level — otherwise the
    internal pipeline plumbing (chunk/compile/scan/...) clutters the primary
    product surface the CLI is meant to present (ADR-047)."""
    try:
        from surfaces.cli.commands.debug import _INTERNAL_MODULES
        return {path.rsplit(".", 1)[-1] for path in _INTERNAL_MODULES.values()}
    except Exception:
        return set()


def load_commands(app: typer.Typer):
    """Dynamically scan and register modules from commands/ package.

    Modules also mounted under `praxis debug` (see debug.py) are skipped
    here — they remain reachable via `praxis debug <name>`, just not at the
    top level.
    """
    commands_dir = pathlib.Path(__file__).parent.parent / "commands"

    # Make sure parent directory is on sys.path
    cli_parent = str(pathlib.Path(__file__).parent.parent.parent)
    if cli_parent not in sys.path:
        sys.path.insert(0, cli_parent)

    internal_only = _internal_only_modules()

    for file in commands_dir.glob("*.py"):
        if file.name == "__init__.py":
            continue

        module_name = file.stem
        if module_name in internal_only:
            continue
        try:
            # Import module relative to root
            module = importlib.import_module(f"surfaces.cli.commands.{module_name}")
            
            # 1. Check if module exports a typer.Typer app
            if hasattr(module, "app") and isinstance(module.app, typer.Typer):
                # Commands are mounted as Typer *groups*, and Click groups stop parsing
                # at the first non-option — so `praxis ask "q" --live` lost the question
                # ("Missing argument") while `--live "q"` worked. Users put the flag
                # after the argument, so allow interspersed args.
                #
                # ONLY for callback-only commands (ask, explain, graph…). A group that
                # really has subcommands must keep the default: with interspersed args it
                # would consume the SUBcommand's flags as its own (`config set-app
                # --app-id …` → usage error).
                if not module.app.registered_commands and not module.app.registered_groups:
                    module.app.info.context_settings = {
                        **(module.app.info.context_settings or {}),
                        "allow_interspersed_args": True,
                    }
                # Add as a subgroup
                app.add_typer(module.app, name=module_name)
            # 2. Check if module exports a function matching the name
            elif hasattr(module, module_name):
                func = getattr(module, module_name)
                if callable(func):
                    app.command(name=module_name)(func)
        except Exception as e:
            # Logging is set up, so log the failure
            from surfaces.cli.core.logger import logger
            logger.error(f"Failed to load command module '{module_name}': {e}")
