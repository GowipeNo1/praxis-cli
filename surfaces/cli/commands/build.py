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
        with console.status(f"Compiling docs from {docs.name}…"):
            e, c = compile_repo_docs(docs, source_repo)
        for x in e:
            entities[x.id] = x
        claims += c
    if code is not None:
        with console.status(f"Compiling source from {code.name}…"):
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
    from surfaces.cli.runtime.contracts.brain_manifest_contract import RepositorySource
    manifest = write_artifact(
        brain_dir,
        workspace_id="spike",
        workspace_name=source_repo,
        repositories=[RepositorySource(id=source_repo, source_commit="")],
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
    _record_build()


def _record_build() -> None:
    """Local-only build counter (ADR-0008). Fail-open — telemetry never breaks a build."""
    try:
        container.get_telemetry_service().record_event("build")
    except Exception:
        pass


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
    console.console.print("\n[bold]Building Company Brain...[/bold]\n")

    from surfaces.cli.commands.skills import (
        collect_certified, compile_registered_repos, skills_store,
    )
    from surfaces.cli.runtime.brain.artifact import write_artifact

    repo_svc = container.get_repository_service()
    with console.status("Compiling repositories…"):
        entities, claims, relationships, repositories = compile_registered_repos(repo_svc)
        # Fold the git-history "why" per repo (best-effort; a non-git dir yields none).
        for r in repo_svc.list_repositories():
            if getattr(r, "enabled", True) and Path(r.path).exists():
                claims += _history_claims(Path(r.path), r.name)
        skills = collect_certified(skills_store())

        manifest = write_artifact(
            container.get_brain_dir(),
            workspace_id="default", workspace_name="default", repositories=repositories,
            entities=entities, claims=claims, relationships=relationships, skills=skills,
        )

    if not repositories:
        console.warning("No repositories registered. Run `praxis repo add <path>` then `praxis sync`.")
    msg = (f"Brain built — {manifest.knowledge_nodes} entities · {manifest.claims} claims "
           f"· {len(skills)} certified skill(s)")
    (console.success if manifest.knowledge_nodes else console.warning)(msg)
    console.console.print(f"  [bold]Repositories:[/bold]  {', '.join(rs.id for rs in repositories) or 'none'}")
    console.console.print(f"  [bold]Brain hash:[/bold]    {manifest.brain_hash[:16]}...")
    # With no repos the brain is empty — don't invite pushing it; register one first.
    next_step = "praxis push" if repositories else "praxis repo add <path>"
    console.console.print(f"\n  Next: {next_step}\n")
    _record_build()
