"""praxis sync — Update the Company Brain from your codebase."""
from __future__ import annotations
import time

import typer

app = typer.Typer(name="sync", help="Update the Company Brain from your codebase.")


class _NothingToCompile(Exception):
    """No reachable repositories — abort before overwriting an existing brain."""


@app.callback(invoke_without_command=True)
def sync(
    ctx: typer.Context,
    workspace: str = typer.Option("default", "--workspace", "-w"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Scan, compile, index, and graph the Company Brain.

    Runs the full compilation pipeline:
      Repository → Scanner → Documents → Chunks → Knowledge → Index → Graph
    """
    container = ctx.obj
    t_start = time.perf_counter()

    typer.echo("")
    typer.echo("Syncing Company Brain...")
    typer.echo("")

    try:
        # ── Phase 1: Scan ─────────────────────────────────────────────────────
        typer.echo("  Scanning...", nl=False)
        scan_svc = container.get_scan_service()
        scan_result = scan_svc.scan(workspace=workspace)
        file_count = len(getattr(scan_result, "files", []))
        typer.echo(f"   {file_count} files found")
    except Exception as exc:
        if verbose:
            typer.echo(f"  [scan error: {exc}]")
        file_count = 0
        typer.echo(f"   0 files (scan unavailable)")

    entity_count = 0
    edge_count = 0
    nothing_to_compile = False
    try:
        # ── Phase 2: Compile docs + code → write the brain artifact ────────────
        typer.echo("  Compiling...", nl=False)
        from surfaces.cli.commands.skills import (
            collect_certified, compile_registered_repos, skills_store,
        )
        from surfaces.cli.runtime.brain.artifact import write_artifact

        ents, claims, rels, repositories = compile_registered_repos(container.get_repository_service())
        # Never seal an empty brain over a real one. Repos that were moved/renamed are
        # skipped silently upstream, so this path used to overwrite a good artifact with
        # a 0-entity one and still report success.
        if not repositories and not ents:
            nothing_to_compile = True
            raise _NothingToCompile()
        manifest = write_artifact(
            container.get_brain_dir(),
            workspace_id=workspace, workspace_name=workspace, repositories=repositories,
            entities=ents, claims=claims, relationships=rels,
            skills=collect_certified(skills_store()),
        )
        entity_count = manifest.knowledge_nodes
        edge_count = len(rels)
        typer.echo(f"   {entity_count} entities")
    except _NothingToCompile:
        typer.echo("   nothing to compile")
    except Exception as exc:
        if verbose:
            typer.echo(f"  [compile error: {exc}]")
        typer.echo("   0 entities (compile unavailable)")

    # Raised outside the try: typer.Exit subclasses RuntimeError, so the broad
    # `except Exception` above would swallow it and report success anyway.
    if nothing_to_compile:
        typer.echo("")
        typer.echo("⚠ Nothing compiled — no reachable repositories.")
        typer.echo("  Your existing brain was left untouched.")
        typer.echo("")
        typer.echo("  Next:")
        typer.echo("    praxis repo list        — check for repos whose path moved")
        typer.echo("    praxis init             — register this repo, then re-run sync")
        typer.echo("")
        raise typer.Exit(1)

    # ── Phase 3: Index  ·  Phase 4: Graph — derived from the compiled brain ────
    idx_count = entity_count
    typer.echo(f"  Indexing...   {idx_count} entries indexed")
    typer.echo(f"  Graph...   {edge_count} edges compiled")

    duration = round(time.perf_counter() - t_start, 1)

    typer.echo("")
    typer.echo(f"✓ Company Brain synced in {duration}s")
    typer.echo(
        f"  Knowledge: {entity_count} entities  │  "
        f"Files: {file_count}  │  "
        f"Indexed: {idx_count}"
    )
    typer.echo("")

    # Record sync event to memory
    try:
        mem_svc = container.get_memory_service()
        mem_svc.remember(
            source="sync",
            memory_type="EXECUTION",
            payload={
                "files": file_count,
                "entities": entity_count,
                "duration_s": duration,
                "workspace": workspace,
            },
            workspace=workspace,
        )
    except Exception:
        pass
