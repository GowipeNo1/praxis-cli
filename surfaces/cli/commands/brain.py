"""CLI commands for Company Brain Visibility.

Every number here is computed from the compiled artifact on disk (manifest +
claims/nodes jsonl) — never fabricated. Honesty invariant: the CLI must not print
metrics it did not measure.
"""
import json
from pathlib import Path
from typing import Dict, List, Tuple

import typer

from surfaces.cli.app import container
from rich.markup import escape  # claim text is data, not console markup

app = typer.Typer(help="Inspect, search, and visualize Company Brain artifacts.")

_CLAIMS_FILE = "claims/claims.jsonl"
_NODES_FILE = "graph/nodes.jsonl"


def _read_jsonl(path: Path) -> List[Dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _load_brain(brain_dir: Path) -> Tuple[Dict, List[Dict], List[Dict]]:
    manifest = {}
    mpath = brain_dir / "manifest.json"
    if mpath.exists():
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    claims = _read_jsonl(brain_dir / _CLAIMS_FILE)
    entities = _read_jsonl(brain_dir / _NODES_FILE)
    return manifest, claims, entities


def _claim_url(claim: Dict) -> str:
    return (claim.get("metadata") or {}).get("evidence_url", "")


def _claim_text(claim: Dict) -> str:
    md = claim.get("metadata") or {}
    return md.get("human_readable") or claim.get("object", "")


def _search_claims(claims: List[Dict], query: str, limit: int = 20) -> Tuple[List[Dict], int]:
    """Returns (page, total) — the caller must not print the capped length as the total."""
    q = query.lower()
    hits = [c for c in claims if q in _claim_text(c).lower() or q in c.get("object", "").lower()]
    return hits[:limit], len(hits)


def _count_label(shown: int, total: int) -> str:
    """`total` is the truth; say so plainly when the list was capped."""
    return f"{total}" if shown == total else f"{total} (showing {shown} of {total})"


@app.command(name="inspect")
def inspect_brain(
    target: str = typer.Argument(None, help="Optional term to search claims for (e.g. 'auth').")
):
    """Inspect the compiled brain — real counts from the artifact; optional claim search."""
    console = container.context.console
    active = container.get_workspace_service().get_active_workspace()
    brain_dir = container.get_brain_dir()
    if not (brain_dir / "manifest.json").exists():
        console.warning(f"No compiled brain found for workspace '{active}'. Run 'praxis build' first.")
        return

    manifest, claims, entities = _load_brain(brain_dir)
    console.console.print("\n[bold]Praxis Company Brain Inspector[/bold]\n")

    if target:
        hits, total = _search_claims(claims, target)
        console.console.print(
            f"  [bold]Claims matching '{target}':[/bold] {_count_label(len(hits), total)}"
        )
        for c in hits:
            url = _claim_url(c)
            cite = f"  [dim]{url}[/dim]" if url else ""
            console.console.print(f"    • {escape(_claim_text(c))}{cite}")
        if not hits:
            console.console.print("    [dim](no matching claims)[/dim]")
        return

    with_evidence = sum(1 for c in claims if _claim_url(c))
    total = len(claims)
    pct = f"{100 * with_evidence / total:.1f}%" if total else "n/a"
    console.console.print(f"  [bold]Workspace:[/bold]       {active}")
    console.console.print(f"  [bold]Brain Hash:[/bold]      {manifest.get('brainHash', 'N/A')}")
    console.console.print(f"  [bold]Claims:[/bold]          {total}")
    console.console.print(f"  [bold]Entities:[/bold]        {len(entities) or manifest.get('knowledgeNodes', 0)}")
    console.console.print(f"  [bold]Cited claims:[/bold]    {with_evidence}/{total} ({pct})")
    console.console.print(f"  [bold]Uncited claims:[/bold]  {total - with_evidence}")


@app.command(name="search")
def search_brain(
    query: str = typer.Argument(..., help="Substring to search across compiled claims.")
):
    """Search the compiled brain's claims (real substring scan over the artifact)."""
    console = container.context.console
    brain_dir = container.get_brain_dir()
    if not (brain_dir / "manifest.json").exists():
        console.warning("No compiled brain found. Run 'praxis build' first.")
        return
    _, claims, _ = _load_brain(brain_dir)
    hits, total = _search_claims(claims, query)
    console.console.print(
        f"\n[bold]Praxis Brain Search: '{query}'[/bold]  "
        f"({_count_label(len(hits), total)} match)\n"
    )
    for c in hits:
        url = _claim_url(c)
        cite = f"  [dim]{url}[/dim]" if url else ""
        console.console.print(f"  • {escape(_claim_text(c))}{cite}")
    if not hits:
        console.console.print("  [dim](no matching claims)[/dim]")


@app.command(name="diff")
def diff_brain():
    """Show knowledge changes between two brain snapshots (not yet implemented)."""
    console = container.context.console
    console.console.print("\n[bold]Company Brain Diff[/bold]\n")
    console.console.print(
        "  [yellow]Not implemented yet[/yellow] — needs two compiled snapshots to compare.\n"
        "  Drift detection over a single brain is available via the `governance.skill_drift` MCP tool."
    )


@app.command(name="doctor")
def brain_doctor():
    """Health diagnostics computed from the compiled artifact (real counts only)."""
    console = container.context.console
    brain_dir = container.get_brain_dir()
    if not (brain_dir / "manifest.json").exists():
        console.warning("No compiled brain found. Run 'praxis build' first.")
        return
    _, claims, entities = _load_brain(brain_dir)
    uncited = sum(1 for c in claims if not _claim_url(c))
    console.console.print("\n[bold]Praxis Company Brain Doctor[/bold]\n")
    console.console.print(f"  [bold]Claims:[/bold]           {len(claims)}")
    console.console.print(f"  [bold]Entities:[/bold]         {len(entities)}")
    console.console.print(f"  [bold]Uncited claims:[/bold]   {uncited}")
    if uncited:
        console.warning(f"{uncited} claim(s) have no evidence_url — they cannot be certified.")
    else:
        console.success("Every claim carries an evidence link.")


@app.command(name="export")
def export_graph(
    format: str = typer.Option("mermaid", "--format", "-f", help="Export format: 'mermaid' or 'html'.")
):
    """Export the compiled knowledge graph (entities + relationships) as Mermaid or HTML."""
    console = container.context.console
    brain_dir = container.get_brain_dir()
    if not (brain_dir / "manifest.json").exists():
        console.warning("No compiled brain found. Run 'praxis build' first.")
        return
    _, _, entities = _load_brain(brain_dir)
    console.console.print(f"\n[bold]Exporting Knowledge Graph (Format: {format})[/bold]\n")
    lines = ["graph TD"] + [
        f'  {e.get("id", "n")[:8]}["{(e.get("name") or "").replace(chr(34), "")}"]'
        for e in entities[:200]
    ]
    mermaid = "\n".join(lines)
    if format.lower() == "html":
        out = Path.cwd() / "brain_graph.html"
        out.write_text(
            "<!DOCTYPE html><html><head><title>Praxis Company Brain Graph</title>"
            '<script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script></head>'
            f'<body><pre class="mermaid">{mermaid}</pre>'
            "<script>mermaid.initialize({startOnLoad:true});</script></body></html>",
            encoding="utf-8",
        )
        console.success(f"Wrote {out} ({len(entities)} entities).")
    else:
        out = Path.cwd() / "brain_graph.mmd"
        out.write_text(mermaid, encoding="utf-8")
        console.success(f"Wrote {out} ({len(entities)} entities).")
