"""praxis REPL — Interactive locked-in terminal agent shell.

Provides a persistent prompt allowing users to run CLI commands or ask questions
directly to the Company Brain in a single session.
"""
from __future__ import annotations
import shlex
import sys
from typing import Any
import typer
import click

# Try importing readline for arrow-key history support
try:
    import readline
except ImportError:
    try:
        import pyreadline as readline
    except ImportError:
        readline = None


def start_repl(ctx: typer.Context) -> None:
    """Start the interactive praxis shell."""
    console = ctx.obj.context.console
    
    console.console.print("[bold cyan]Welcome to the Praxis Interactive Shell![/bold cyan]")
    console.console.print("Type any [bold green]praxis[/bold green] command (e.g. [bold]sync[/bold], [bold]status[/bold]) or ask a question directly.")
    console.console.print("Type [bold yellow]exit[/bold yellow] or [bold yellow]quit[/bold yellow] to leave the shell.\n")

    # Set up basic readline history if available
    if readline:
        readline.parse_and_bind("tab: complete")

    while True:
        try:
            # Styled prompt: praxis >
            prompt_prefix = click.style("praxis", fg="magenta", bold=True)
            prompt_arrow = click.style(" > ", fg="cyan", bold=True)
            
            # Read line
            try:
                line = input(f"{prompt_prefix}{prompt_arrow}").strip()
            except (KeyboardInterrupt, EOFError):
                typer.echo("")
                console.console.print("[bold yellow]Goodbye![/bold yellow]")
                break

            if not line:
                continue

            # Check exit
            if line.lower() in ("exit", "quit", "/exit", "/quit"):
                console.console.print("[bold yellow]Goodbye![/bold yellow]")
                break

            # Parse command and args
            try:
                parts = shlex.split(line)
            except ValueError as exc:
                console.error(f"Invalid input format: {exc}")
                continue

            cmd_name = parts[0]
            args = parts[1:]

            # Strip leading 'praxis' if present
            if cmd_name.lower() == "praxis":
                if len(parts) > 1:
                    cmd_name = parts[1]
                    args = parts[2:]
                else:
                    continue

            # Get main click Group
            main_group = ctx.command
            if hasattr(main_group, "get_command"):
                sub_cmd = main_group.get_command(ctx, cmd_name)
            else:
                sub_cmd = None

            if sub_cmd:
                # If command exists, invoke click subcommand programmatically
                try:
                    # Propagate context and container object
                    sub_ctx = sub_cmd.make_context(cmd_name, args, parent=ctx)
                    sub_ctx.obj = ctx.obj
                    with sub_ctx:
                        sub_cmd.invoke(sub_ctx)
                except click.exceptions.Exit as exc:
                    # Typer/Click exit exceptions are normal command flows
                    if exc.exit_code != 0:
                        console.error(f"Command exited with code {exc.exit_code}")
                except click.exceptions.ClickException as exc:
                    console.error(str(exc))
                except Exception as exc:
                    console.error(f"Unexpected error running command: {exc}")
            else:
                # No subcommand found -> treat as a question to praxis ask
                ask_cmd = main_group.get_command(ctx, "ask")
                if ask_cmd:
                    try:
                        # Call ask subcommand with the input line as the single argument
                        sub_ctx = ask_cmd.make_context("ask", [line], parent=ctx)
                        sub_ctx.obj = ctx.obj
                        with sub_ctx:
                            ask_cmd.invoke(sub_ctx)
                    except Exception as exc:
                        console.error(f"Unexpected error querying Company Brain: {exc}")
                else:
                    console.error(f"Command '{cmd_name}' not recognized and Company Brain query is unavailable.")

        except Exception as exc:
            console.error(f"An unexpected shell error occurred: {exc}")
            typer.echo("")
