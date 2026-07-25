"""praxis explain — surface real, evidence-backed knowledge from the compiled brain.

No fabrication: everything printed is loaded from the local brain artifact. If the
topic isn't in the brain, that is said plainly rather than invented.
"""
import re

import typer

from surfaces.cli.app import container

app = typer.Typer(help="Explain a component from the compiled Company Brain.")

_MD_NOISE = re.compile(r"\*\*|__|`")


def clean_evidence(text: str, limit: int = 120) -> str:
    """Tidy a claim's evidence text FOR DISPLAY ONLY.

    Strips markdown emphasis markers and collapses whitespace so terminal output reads
    as prose instead of raw source, and truncates on a word boundary with a real
    ellipsis. The artifact keeps the verbatim `object` untouched — faithfulness
    (ADR-0001) is a property of the stored claim, not of how we print it.
    """
    flat = " ".join(_MD_NOISE.sub("", text).split())
    if len(flat) > limit:
        flat = flat[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"
    elif " " in flat and flat[-1] not in ".!?…\"'”)":
        # Prose evidence spans are excerpts and can end mid-sentence; say so rather than
        # letting it look mangled. A single token (a code identifier like "UpdateService")
        # is the whole value, not an excerpt — never imply it was cut.
        flat += "…"
    return flat


@app.callback(invoke_without_command=True)
def explain(
    topic: str = typer.Argument(..., help="Topic or component to explain (e.g. 'auth')")
):
    """Explain a component using only evidence compiled into the Company Brain."""
    from surfaces.cli.core.errors import BrainError
    from surfaces.cli.runtime.brain.artifact import load_artifact

    console = container.context.console
    console.console.print(f"\n[bold]Praxis Brain Explanation: '{topic}'[/bold]\n")

    try:
        brain = load_artifact(container.get_brain_dir(), verify=False)
    except BrainError:
        console.console.print(
            "  No brain artifact yet — nothing has been compiled.\n\n"
            "  [bold]Next:[/bold]\n"
            "    praxis init             [dim]# register this repo (once per project)[/dim]\n"
            "    praxis build            [dim]# compile it into your Company Brain[/dim]\n"
            "    praxis explain <topic>  [dim]# then ask again[/dim]\n"
        )
        raise typer.Exit(1)

    t = topic.lower()
    entities = [e for e in brain.entities
                if t in e.name.lower() or t in e.id.lower() or t in (e.document or "").lower()]
    claims = [c for c in brain.claims
              if t in c.subject.lower() or t in c.predicate.lower() or t in c.object.lower()]

    if not entities and not claims:
        console.console.print(
            f"  No evidence for '{topic}' in the current brain "
            f"({brain.manifest.knowledge_nodes} entities, {brain.manifest.claims} claims).\n\n"
            f"  Try another topic, or compile more with [bold]praxis build[/bold] "
            f"([bold]--docs .[/bold] to include this repo's markdown).\n"
        )
        return

    # Brain-derived text is escaped: a claim containing square brackets would otherwise
    # be parsed as rich console markup.
    from rich.markup import escape

    if entities:
        console.console.print("  [bold]Components[/bold]")
        for e in entities[:10]:
            console.console.print(f"    [green]•[/green] [cyan]{escape(e.name)}[/cyan] "
                                  f"([italic]{escape(e.kind)}[/italic]) — {escape(str(e.document))}")
        console.console.print("")
    if claims:
        console.console.print("  [bold]Claims (evidence-backed)[/bold]")
        for c in claims[:10]:
            # Subject/predicate/confidence render as a metadata line, not a sentence —
            # extracted predicates ("prohibits", "has_convention") don't read as prose.
            console.console.print(
                f"    [green]•[/green] [cyan]{escape(c.subject)}[/cyan] "
                f"[dim]·[/dim] [dim]{escape(c.predicate)}[/dim] "
                f"[dim]· confidence {c.confidence:.2f}[/dim]"
            )
            console.console.print(f"      “{escape(clean_evidence(c.object))}”")
        console.console.print("")
    if len(entities) > 10 or len(claims) > 10:
        console.console.print("  [dim]…truncated. Narrow the topic to see the rest.[/dim]\n")
