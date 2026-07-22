"""CLI adapter for praxis policy <subcommand>."""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Evaluate rules and policies against compiled repository graph.")


@app.command(name="evaluate")
def evaluate(
    repo: str = typer.Argument(..., help="Repository name."),
    force: bool = typer.Option(False, "--force", "-f", help="Force re-evaluation bypassing cache."),
):
    """Evaluate workspace policies against knowledge graph."""
    console = container.context.console
    runtime = container.get_policy_runtime()

    console.console.print(f"\n[bold]Evaluating policies for repository:[/bold] {repo}\n")
    results = runtime.evaluate(repo, force)

    if not results:
        console.console.print("  [yellow]No active policies registered.[/yellow]")
        return

    violations_found = False
    for r in results:
        status_text = "[bold green]PASSED[/bold green]" if r.passed else "[bold red]FAILED[/bold red]"
        console.console.print(f"  ● Policy: [bold]{r.policy.name}[/bold] ({r.policy.id}) ➔ {status_text}")
        if r.violations:
            violations_found = True
            for v in r.violations:
                console.console.print(f"    - [yellow]{v.severity.value:<8}[/yellow] [bold]{v.uri}[/bold] ➔ {v.message}")

    if not violations_found:
        console.success("All policies passed successfully!")


@app.command(name="list")
def list_policies():
    """List all workspace policies."""
    console = container.context.console
    runtime = container.get_policy_runtime()

    policies = runtime.list_policies()
    console.console.print("\n[bold]Registered Workspace Policies:[/bold]\n")
    if not policies:
        console.console.print("  [yellow]No policies registered.[/yellow]")
    else:
        for p in policies:
            status = "enabled" if p.enabled else "disabled"
            console.console.print(f"  ● [bold]{p.name}[/bold] ({p.id}) [{status}]")
            console.console.print(f"    Description: {p.description}")


@app.command(name="show")
def show_policy(
    policy_id: str = typer.Argument(..., help="Policy ID."),
):
    """Show details of a specific policy."""
    console = container.context.console
    runtime = container.get_policy_runtime()

    matched = None
    for p in runtime.list_policies():
        if p.id == policy_id:
            matched = p
            break

    if not matched:
        console.console.print(f"  [red]Policy not found: {policy_id}[/red]")
    else:
        console.console.print(f"\n[bold magenta]Policy: {matched.name} ({matched.id})[/bold magenta]")
        console.console.print(f"  Description: {matched.description}")
        console.console.print(f"  Severity:    {matched.severity.value}")
        console.console.print(f"  Rules ({len(matched.rules)}):")
        for r in matched.rules:
            console.console.print(f"    - [{r.category.value}] [bold]{r.id}[/bold]: {r.expression}")


@app.command(name="stats")
def stats_policy(
    repo: str = typer.Argument(..., help="Repository name."),
):
    """Show policy engine stats."""
    console = container.context.console
    runtime = container.get_policy_runtime()

    s = runtime.statistics(repo)
    console.console.print(f"\n[bold]Policy Engine Statistics: {repo}[/bold]")
    console.console.print(f"  Total Policies: {s.get('total_policies')}")
    console.console.print(f"  Rules Count:    {s.get('rules_count')}")
    console.console.print(f"  Enabled Count:  {s.get('enabled_count')}")


@app.command(name="explain")
def explain_policy():
    """Explain last evaluation diagnostics."""
    console = container.context.console
    runtime = container.get_policy_runtime()

    diag = runtime.diagnostics()
    console.console.print("\n[bold magenta]Policy Evaluation Diagnostics:[/bold magenta]")
    if not diag:
        console.console.print("  [yellow]No diagnostics cached yet. Run evaluate first.[/yellow]")
    else:
        console.console.print(f"  Policies Checked:   {diag.get('policies')}")
        console.console.print(f"  Rules Evaluated:    {diag.get('rules')}")
        console.console.print(f"  Violations Found:   {diag.get('violations')}")
        console.console.print(f"  Evaluation Time:    {diag.get('duration_ms')} ms")

