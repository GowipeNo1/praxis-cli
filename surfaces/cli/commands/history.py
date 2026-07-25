"""praxis history — mine git history into beyond-checkout claims (Sprint 49-A).

  praxis history scan <repo>     Mine history → claims → review sheet
  praxis history review <repo>   Show where to mark verdicts
  praxis history gate <repo>     Score reviewed claims against the 80% gate
"""
import json

import typer

from surfaces.cli.app import container
from rich.markup import escape  # claim text is data, not console markup

app = typer.Typer(help="Mine git history into evidence-backed claims.")


@app.command(name="scan")
def scan(
    repo: str = typer.Argument(..., help="Registered repository name."),
    max_commits: int = typer.Option(2000, "--max-commits", help="History depth to mine."),
    show: int = typer.Option(15, "--show", "-n", help="Sample claims to print."),
    json_out: bool = typer.Option(False, "--json", help="Output claims as JSON."),
):
    """Mine a repository's git history and write a review sheet."""
    console = container.context.console
    service = container.get_history_service()

    claims, stats = service.scan(repo, max_commits=max_commits)
    if json_out:
        typer.echo(json.dumps([c.to_dict() for c in claims], indent=2))
        return

    sheet = service.write_review(repo, claims)
    console.console.print(f"\n[bold]Git history mined:[/bold] {repo}")
    console.console.print(
        f"  {stats.commit_count} commits · {stats.file_count} files · {stats.author_count} authors"
    )
    console.console.print(f"  [bold]{len(claims)} claims[/bold] written to {sheet}\n")

    by_pred: dict = {}
    for c in claims:
        by_pred.setdefault(c.predicate, 0)
        by_pred[c.predicate] += 1
    for pred, n in sorted(by_pred.items()):
        console.console.print(f"    {pred:<22} {n}")

    if not claims:
        # An empty sheet has nothing to mark; sending the user to review it is a dead end.
        console.console.print(
            f"\n  Nothing to review — this history yielded no claims.\n"
            f"  Mine deeper with `praxis history scan {repo} --max-commits 10000`, "
            f"or pick a repo with more history.\n"
        )
        return

    console.console.print(f"\n  [bold]Sample:[/bold]")
    for c in claims[:show]:
        stmt = c.metadata.get("human_readable", f"{c.subject} {c.predicate} {c.object}")
        console.console.print(f"    [dim]({c.confidence:.2f})[/dim] {escape(stmt)}")
    if len(claims) > show:
        console.console.print(f"    [dim]... and {len(claims) - show} more[/dim]")

    console.console.print(
        f"\n  Next: mark each line's verdict in the sheet, then "
        f"`praxis history gate {repo}`\n"
    )


@app.command(name="review")
def review(repo: str = typer.Argument(..., help="Registered repository name.")):
    """Show the review sheet path and instructions."""
    console = container.context.console
    service = container.get_history_service()
    sheet = service.sheet_path(repo)
    if not sheet.exists():
        console.warning(f"No review sheet yet. Run `praxis history scan {repo}` first.")
        raise typer.Exit(1)
    console.console.print(f"\n[bold]Review sheet:[/bold] {sheet}")
    console.console.print(
        '  Set each line\'s "verdict" to "correct", "wrong", or "unsure".'
    )
    console.console.print(f"  Then run: praxis history gate {repo}\n")


@app.command(name="gate")
def gate(
    repo: str = typer.Argument(..., help="Registered repository name."),
    json_out: bool = typer.Option(False, "--json", help="Output result as JSON."),
):
    """Score reviewed claims against the Sprint 49-A quality gate (80% precision)."""
    console = container.context.console
    service = container.get_history_service()
    result = service.gate(repo)

    if json_out:
        typer.echo(json.dumps(result.to_dict(), indent=2))
        raise typer.Exit(0 if result.passed else 1)

    icon = "[bold green]✓ PASS[/bold green]" if result.passed else "[bold red]✗ FAIL[/bold red]"
    console.console.print(f"\n  {icon}  Claim Quality Gate — {repo}")
    console.console.print(
        f"  Precision: [bold]{result.precision_display}[/bold] "
        f"(threshold {result.threshold:.0%})"
    )
    console.console.print(
        f"  Correct {result.correct} · Wrong {result.wrong} · "
        f"Unsure {result.unsure} · Total {result.total}"
    )
    if result.by_predicate:
        console.console.print("\n  [bold]By predicate:[/bold]")
        for pred, b in sorted(result.by_predicate.items()):
            console.console.print(
                f"    {pred:<22} ✓{b['correct']} ✗{b['wrong']} ?{b['unsure']}"
            )
    console.console.print(f"\n  {result.reason}\n")
    raise typer.Exit(0 if result.passed else 1)
