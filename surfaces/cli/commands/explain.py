"""praxis explain — surface real, evidence-backed knowledge from the compiled brain.

No fabrication: everything printed is loaded from the local brain artifact. If the
topic isn't in the brain, that is said plainly rather than invented.
"""
import re

import typer

app = typer.Typer(help="Explain a component from the compiled Company Brain.")

_LEADING_MARKER = re.compile(r"^\s*[-*+]\s+")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
_CODE = re.compile(r"`([^`]+)`")


def render_evidence(text: str, limit: int | None = 120) -> str:
    """Render a claim's evidence for the DEFAULT (non-verbatim) view.

    Markdown emphasis becomes terminal styling — `**must**` prints bold, `` `x` ``
    prints as code — so every content word is *preserved and shown styled*, never
    deleted (the old `clean_evidence` stripped the markers and then quoted the
    altered text, which falsified the citation). A leading list marker and inline
    link syntax are unwrapped as markdown structure, not prose. Returns a
    Rich-markup string: the evidence text is escaped first so brackets in the data
    can't be parsed as markup; only the styling tags we add are live markup.

    Faithfulness (ADR-0001) is a property of the stored `object`, not of this view;
    the exact stored bytes are one flag away — `explain --verbatim`.

    `limit=None` disables truncation entirely — `ask` renders whole claims, since
    a truncated answer is a wrong answer.
    """
    from rich.markup import escape

    s = _LINK.sub(r"\1", _LEADING_MARKER.sub("", " ".join(text.split())))
    truncated = False
    if limit is not None and len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.")
        truncated = True
    s = escape(s)
    s = _BOLD.sub(lambda m: f"[bold]{m.group(1) or m.group(2)}[/bold]", s)
    s = _CODE.sub(r"[cyan]\1[/cyan]", s)
    return s + ("…" if truncated else "")


@app.callback(invoke_without_command=True)
def explain(
    topic: str = typer.Argument(..., help="Topic or component to explain (e.g. 'auth')"),
    verbatim: bool = typer.Option(
        False, "--verbatim",
        help="Print each claim's stored evidence object exactly, unstyled and untruncated.",
    ),
):
    """Explain a component using only evidence compiled into the Company Brain."""
    # Imported here, not at module scope: `surfaces.cli.app` imports every command
    # module at startup, so a module-level import of it means anything importing
    # this module *first* re-enters a half-built app and silently loses `explain`
    # from the command table.
    from surfaces.cli.app import container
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
            if verbatim:
                # Exact stored bytes — no styling, no truncation, no quote glyphs that
                # could imply an altered string is the citation. typer.echo does not
                # parse Rich markup, so what prints is the object verbatim.
                typer.echo(f"      {c.object}")
            else:
                console.console.print(f"      {render_evidence(c.object)}")
        console.console.print("")
    if len(entities) > 10 or len(claims) > 10:
        console.console.print("  [dim]…truncated. Narrow the topic to see the rest.[/dim]\n")
