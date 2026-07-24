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


def _history_claims(repo_path: Path, repo: str) -> list:
    """Git-history claims for a repo, best-effort — a non-git dir yields none.
    Reuses the same extractor `praxis build` (workspace flow) folds in."""
    try:
        from surfaces.cli.core.git import GitProvider
        from surfaces.cli.runtime.history.git_history import GitHistoryScanner

        return GitHistoryScanner(GitProvider(str(repo_path)), repo).scan()
    except Exception:
        return []


def _build_offline(docs: Path | None, code: Path | None, repo: str) -> None:
    """Compile a repo's own docs and/or source (+ git history) -> one sealed brain.
    Deterministic, offline, no LLM (ADR-0005). His code never leaves his machine.

    `--docs` alone reproduces today's brain byte-for-byte (no history folded); the
    architecture graph + git history come in with `--code`."""
    console = container.context.console
    from surfaces.cli.commands.skills import (
        DEFAULT_REPO,
        collect_certified,
        compile_repo_code,
        compile_repo_docs,
        skills_store,
    )
    from surfaces.cli.runtime.brain.artifact import write_artifact

    for path in (docs, code):
        if path is not None and not path.exists():
            console.warning(f"No repo at {path}")
            raise typer.Exit(1)

    start = time.perf_counter()
    target = code or docs  # both usually point at the same repo root
    source_repo = repo if repo != DEFAULT_REPO else f"local/{target.resolve().name}"

    entities: dict = {}
    claims: list = []
    relationships: list = []
    if docs is not None:
        e, c = compile_repo_docs(docs, source_repo)
        for x in e:
            entities[x.id] = x
        claims += c
    if code is not None:
        e, c, r = compile_repo_code(code, source_repo)
        for x in e:
            entities[x.id] = x
        claims += c
        relationships += r
        # Git history is the beyond-checkout "why"; fold it on the architecture
        # path only, so `--docs`-alone stays byte-identical to today's brain.
        claims += _history_claims(target, source_repo)

    skills = collect_certified(skills_store())
    brain_dir = container.get_brain_dir()
    manifest = write_artifact(
        brain_dir,
        workspace_id="spike",
        workspace_name=source_repo,
        repositories=[],
        entities=list(entities.values()),
        claims=claims,
        relationships=relationships,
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
    code: Path = typer.Option(
        None, help="Build a faithful architecture graph from a repo's own source (offline, no LLM). Merges with --docs."
    ),
    repo: str = typer.Option("astral-sh/ruff", help="Repo slug / source label (with --docs/--code)."),
) -> None:
    """Build the Company Brain artifact from compiled knowledge + git history."""
    if ctx.invoked_subcommand is not None:
        return
    if docs is not None or code is not None:
        _build_offline(docs, code, repo)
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
