"""praxis build — Compile the workspace's Company Brain artifact.

Two paths, one command:

  praxis build                Combine already-compiled knowledge (`praxis compile
                              build`) with git-history claims and render skills into
                              the workspace's brain/ (the harvested workspace flow).
  praxis build --docs <path>  The partner path (ADR-0005): compile a repo's OWN
                              markdown (CONTRIBUTING/ADRs/README) offline with NO
                              third-party LLM, fold every certified skill, and seal.
                              His code never leaves his machine.
"""
from __future__ import annotations

import time
from pathlib import Path

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Compile the Company Brain artifact.")


def _build_from_docs(docs: Path, repo: str) -> None:
    """Compile a repo's own markdown docs -> claims -> fold certified skills -> seal.
    Mirrors the praxis compiler's `build --docs`; deterministic, offline, no LLM."""
    console = container.context.console
    from surfaces.cli.commands.skills import (
        DEFAULT_REPO,
        collect_certified,
        compile_repo_docs,
        skills_store,
    )
    from surfaces.cli.runtime.brain.artifact import write_artifact

    if not docs.exists():
        console.warning(f"No repo at {docs}")
        raise typer.Exit(1)

    start = time.perf_counter()
    source_repo = repo if repo != DEFAULT_REPO else f"local/{docs.resolve().name}"
    entities, claims = compile_repo_docs(docs, source_repo)
    skills = collect_certified(skills_store())
    brain_dir = container.get_brain_dir()
    manifest = write_artifact(
        brain_dir,
        workspace_id="spike",
        workspace_name=source_repo,
        repositories=[],
        entities=entities,
        claims=claims,
        relationships=[],
        skills=skills,
    )
    elapsed = time.perf_counter() - start
    console.success(
        f"Brain built — {manifest.knowledge_nodes} entities · {manifest.claims} claims "
        f"· {len(skills)} certified skill(s)"
    )
    console.console.print(f"  [bold]Brain hash:[/bold]    {manifest.brain_hash[:16]}...")
    console.console.print(f"  [dim]built in {elapsed:.1f}s[/dim]")
    if not skills:
        console.warning("No certified skills yet — run `praxis skills draft --docs <path>` then `praxis skills approve`.")
    console.console.print(f"\n  Next: praxis push\n")


@app.callback(invoke_without_command=True)
def build(
    ctx: typer.Context,
    docs: Path = typer.Option(
        None, help="Build from a repo's own markdown docs (offline, no LLM) instead of the workspace flow."
    ),
    repo: str = typer.Option("astral-sh/ruff", help="Repo slug / docs source label (with --docs)."),
) -> None:
    """Build the Company Brain artifact from compiled knowledge + git history."""
    if ctx.invoked_subcommand is not None:
        return
    if docs is not None:
        _build_from_docs(docs, repo)
        return
    console = container.context.console
    service = container.get_brain_export_service()

    console.console.print("\n[bold]Building Company Brain...[/bold]\n")
    report = service.build()
    m = report.manifest

    if not report.repositories_compiled:
        console.warning(
            "No repositories were compiled. Run `praxis sync` first."
        )

    console.success(
        f"Brain built — {m.knowledge_nodes} entities · {m.claims} claims"
    )
    console.console.print(f"  [bold]Repositories:[/bold]  {', '.join(report.repositories_compiled) or 'none'}")
    if report.repositories_skipped:
        console.console.print(
            f"  [dim]Skipped (not compiled):[/dim] {', '.join(report.repositories_skipped)}"
        )
    if report.repositories_with_history:
        console.console.print(
            f"  [bold]History-enriched:[/bold] {', '.join(report.repositories_with_history)}"
        )
    else:
        console.console.print(
            "  [dim]No git-history claims (run `praxis history scan <repo>`).[/dim]"
        )
    console.console.print(f"  [bold]Brain hash:[/bold]    {m.brain_hash[:16]}...")
    console.console.print(f"\n  Next: praxis push\n")
