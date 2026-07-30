"""praxis status — Show Company Brain health at a glance."""
from __future__ import annotations
import time

import typer

app = typer.Typer(name="status", help="Show Company Brain health.")


@app.callback(invoke_without_command=True)
def status(
    ctx: typer.Context,
    workspace: str = typer.Option(None, "--workspace", "-w"),
    json_out: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Display a health overview of your Company Brain.

    Shows knowledge entity count, memory records, active policies,
    available connectors, and overall status.
    """
    import json as _json
    container = ctx.obj
    # No --workspace given → show the real active workspace (env / local .praxis
    # pin / global config), not a hardcoded "default" that ignores `workspace use`.
    if workspace is None:
        try:
            workspace = container.get_active_workspace_name()
        except Exception:
            workspace = "default"
    summary: dict = {
        "workspace": workspace,
        "knowledge_entities": 0,
        "memory_records": 0,
        "active_policies": 0,
        "connectors": [],
        "status": "unknown",
        "checks": {},
    }

    # Knowledge
    try:
        kr = container.get_knowledge_runtime()
        stats = kr.get_statistics() if hasattr(kr, "get_statistics") else {}
        summary["knowledge_entities"] = stats.get(
            "total_nodes", stats.get("entity_count", 0)
        )
        summary["checks"]["knowledge"] = "✓"
    except Exception:
        summary["checks"]["knowledge"] = "⚠"

    # Memory
    try:
        from surfaces.cli.runtime.memory.contracts.memory_query import MemoryQuery
        mem_svc = container.get_memory_service()
        result = mem_svc.query(MemoryQuery())
        summary["memory_records"] = result.total
        summary["checks"]["memory"] = "✓"
    except Exception:
        summary["checks"]["memory"] = "⚠"

    # Policies
    try:
        pol_svc = container.get_policy_service()
        pol_stats = pol_svc.summary() if hasattr(pol_svc, "summary") else {}
        summary["active_policies"] = pol_stats.get("total_policies", 0)
        summary["checks"]["policies"] = "✓"
    except Exception:
        summary["checks"]["policies"] = "⚠"

    # Connectors
    try:
        from surfaces.cli.runtime.connector.connector_registry import build_default_registry
        reg = build_default_registry()
        summary["connectors"] = reg.list_ids()
        summary["checks"]["connectors"] = "✓"
    except Exception:
        summary["checks"]["connectors"] = "⚠"

    # Company Brain artifact (Sprint 49-B) — local-only, no network call.
    # Use `praxis push`/`praxis pull` to check hosted reachability.
    summary["brain"] = None
    try:
        brain_dir = container.get_brain_dir()
        if (brain_dir / "manifest.json").exists():
            from praxis.brain.artifact import load_artifact
            brain = load_artifact(brain_dir, verify=True)
            summary["brain"] = {
                "entities": brain.manifest.knowledge_nodes,
                "claims": brain.manifest.claims,
                "brain_hash": brain.manifest.brain_hash[:16],
                "generated_at": brain.manifest.generated_at,
                "repositories": [r.id for r in brain.manifest.repositories],
            }
            # The sealed brain is the source of truth for what's compiled. The
            # per-workspace retrieval index the offline compile never populates
            # would otherwise report 0 here and contradict the Brain line.
            summary["knowledge_entities"] = brain.manifest.knowledge_nodes
            # A sealed brain with 0 entities is not "Healthy" — the compile found
            # no supported source or rule-shaped docs. Warn so status stops ticking
            # green over an empty brain (and the overall status drops off Healthy).
            summary["checks"]["brain"] = "✓" if brain.manifest.knowledge_nodes else "⚠"
        else:
            summary["checks"]["brain"] = "⚠"
    except Exception:
        summary["checks"]["brain"] = "⚠"

    # Executions — certified-skill reads served over MCP. This is the
    # "executions/week" signal the partner kit says to measure; it was written
    # to skill_reads.jsonl but nothing read it back, so the partner had no way
    # to see it (S-R10). Local-only, no network call.
    # Per-actor breakdown (S-M1): a workspace is multiplayer, so an unattributed
    # count cannot answer "is my teammate's agent using what I certified?"
    summary["executions"] = {"total": 0, "last_7d": 0, "by_actor": {}}
    try:
        import datetime as _dt
        meter = container.get_brain_dir().parent / "skill_reads.jsonl"
        if meter.exists():
            cutoff = _dt.datetime.now() - _dt.timedelta(days=7)
            total = week = 0
            by_actor: dict = {}
            for line in meter.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                total += 1
                try:
                    rec = _json.loads(line)
                    # Rows written before S-M1 carry no actor — shown as such,
                    # never folded into whoever is running status now.
                    actor = rec.get("actor") or "unattributed"
                    by_actor[actor] = by_actor.get(actor, 0) + 1
                    if _dt.datetime.fromisoformat(rec["at"]) >= cutoff:
                        week += 1
                except Exception:
                    pass  # a malformed row still counts toward total, not the week
            summary["executions"] = {"total": total, "last_7d": week, "by_actor": by_actor}
    except Exception:
        pass

    # Overall status
    failing = [k for k, v in summary["checks"].items() if v == "✗"]
    warnings = [k for k, v in summary["checks"].items() if v == "⚠"]
    if failing:
        summary["status"] = "degraded"
    elif warnings:
        summary["status"] = "partial"
    else:
        summary["status"] = "healthy"

    if json_out:
        typer.echo(_json.dumps(summary, indent=2))
        return

    # ── Formatted output ──────────────────────────────────────────────────────
    status_icon = {"healthy": "✓", "partial": "⚠", "degraded": "✗", "unknown": "?"}.get(
        summary["status"], "?"
    )

    typer.echo("")
    typer.echo("Company Brain Status")
    typer.echo("")
    typer.echo(f"  Workspace    : {workspace}")
    typer.echo(
        f"  Knowledge    : {summary['knowledge_entities']} entities "
        f"{summary['checks'].get('knowledge', '?')}"
    )
    typer.echo(
        f"  Memory       : {summary['memory_records']} records "
        f"{summary['checks'].get('memory', '?')}"
    )
    typer.echo(
        f"  Policies     : {summary['active_policies']} active "
        f"{summary['checks'].get('policies', '?')}"
    )
    connectors_str = ", ".join(summary["connectors"]) if summary["connectors"] else "none"
    typer.echo(
        f"  Connectors   : {connectors_str} "
        f"{summary['checks'].get('connectors', '?')}"
    )
    if summary["brain"]:
        b = summary["brain"]
        typer.echo(
            f"  Brain        : {b['entities']} entities, {b['claims']} claims "
            f"(hash {b['brain_hash']}...) {summary['checks'].get('brain', '?')}"
        )
        repos_str = ", ".join(b["repositories"]) if b["repositories"] else "none"
        typer.echo(f"                 built from: {repos_str}")
        if not b["entities"]:
            typer.echo(
                "                 0 entities — no supported source or rule-shaped "
                "docs found; see `praxis doctor`"
            )
    else:
        typer.echo(
            f"  Brain        : not built {summary['checks'].get('brain', '?')} "
            f"(run `praxis build`)"
        )
    ex = summary["executions"]
    typer.echo(
        f"  Executions   : {ex['total']} skill reads "
        f"({ex['last_7d']} in last 7 days)"
    )
    for actor, n in sorted(ex.get("by_actor", {}).items(), key=lambda kv: (-kv[1], kv[0])):
        typer.echo(f"                 {actor}: {n}")
    typer.echo("")
    typer.echo(f"  Status: {status_icon} {summary['status'].capitalize()}")
    typer.echo("")
