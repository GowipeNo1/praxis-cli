"""praxis explain — surface real, evidence-backed knowledge from the compiled brain.

No fabrication: everything printed is loaded from the local brain artifact. If the
topic isn't in the brain, that is said plainly rather than invented.
"""
import typer

from surfaces.cli.app import container

app = typer.Typer(help="Explain a component from the compiled Company Brain.")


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
            "  No brain artifact yet. Run [bold]praxis sync[/bold] then [bold]praxis build[/bold].\n"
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
            f"({brain.manifest.knowledge_nodes} entities, {brain.manifest.claims} claims).\n"
            f"  Compile more with [bold]praxis sync[/bold], or try another topic.\n"
        )
        return

    if entities:
        console.console.print("  [bold]Components[/bold]")
        for e in entities[:10]:
            console.console.print(f"    [green]•[/green] [cyan]{e.name}[/cyan] "
                                  f"([italic]{e.kind}[/italic]) — {e.document}")
        console.console.print("")
    if claims:
        console.console.print("  [bold]Claims (evidence-backed)[/bold]")
        for c in claims[:15]:
            console.console.print(f"    [green]•[/green] {c.subject} [dim]{c.predicate}[/dim] "
                                  f"{c.object}  [dim](confidence {c.confidence:.2f})[/dim]")
        console.console.print("")
    if len(entities) > 10 or len(claims) > 15:
        console.console.print("  [dim]…truncated. Narrow the topic to see the rest.[/dim]\n")
