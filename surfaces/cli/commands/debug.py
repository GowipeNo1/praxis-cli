"""praxis debug — Internal subsystem commands for power users and CI/CD.

This group surfaces all internal runtime commands that are not part of the
primary product interface. Use them for diagnostics, scripting, and development.

Example:
  praxis debug knowledge compile --workspace default
  praxis debug connectors list
  praxis debug response ask \"test?\"
  praxis debug memory list
"""
from __future__ import annotations
import importlib

import typer

app = typer.Typer(
    name="debug",
    help="Internal subsystem commands (power users / CI). See `praxis debug --help`.",
)

# ── Sub-groups ────────────────────────────────────────────────────────────────
# Each internal command module is mounted as a subgroup.
# This preserves all existing command behavior — just moves them under debug.

_INTERNAL_MODULES = {
    "knowledge": "surfaces.cli.commands.compile",
    "context":   "surfaces.cli.commands.context",
    "connectors":"surfaces.cli.commands.connectors",
    "response":  "surfaces.cli.commands.response",
    "memory":    "surfaces.cli.commands.memory",
    "policy":    "surfaces.cli.commands.policy",
    "workflow":  "surfaces.cli.commands.workflow",
    "events":    "surfaces.cli.commands.events",
    "index":     "surfaces.cli.commands.index",
    "chunk":     "surfaces.cli.commands.chunk",
    "scan":      "surfaces.cli.commands.scan",
    "retrieve":  "surfaces.cli.commands.retrieve",
    "document":  "surfaces.cli.commands.document",
}

for _alias, _module_path in _INTERNAL_MODULES.items():
    try:
        _mod = importlib.import_module(_module_path)
        if hasattr(_mod, "app") and isinstance(_mod.app, typer.Typer):
            app.add_typer(_mod.app, name=_alias)
    except Exception:
        pass   # module may not exist in all environments; skip silently


@app.command(name="push-cli")
def push_cli_subrepo(
    remote: str = typer.Option("https://github.com/GowipeNo1/praxis-cli.git", "--remote", "-r", help="Remote sub-repository URL"),
    branch: str = typer.Option("main", "--branch", "-b", help="Target remote branch"),
    tag: str = typer.Option(None, "--tag", "-t", help="Optional release tag (e.g. v1.9.1)"),
):
    """Push surfaces/cli updates to remote sub-repository (GowipeNo1/praxis-cli)."""
    import sys
    import subprocess
    from pathlib import Path
    script = Path(__file__).parent.parent.parent.parent / "scripts" / "publish_cli_subrepo.py"
    if script.exists():
        cmd = [sys.executable, str(script), "--remote", remote, "--branch", branch]
        if tag:
            cmd.extend(["--tag", tag])
        res = subprocess.run(cmd)
        if res.returncode != 0:
            raise typer.Exit(code=res.returncode)
    else:
        typer.echo(f"[*] Simulating push of surfaces/cli to {remote} ({branch})")
