"""CLI adapter for praxis workflow <subcommand>."""
import typer
from surfaces.cli.app import container

app = typer.Typer(help="Orchestrate and execute automated repository workflows.")


@app.command(name="run")
def run(
    workflow_id: str = typer.Argument(..., help="Workflow ID to execute."),
    repo: str = typer.Argument(..., help="Repository name."),
):
    """Run an automation workflow DAG."""
    console = container.context.console
    runtime = container.get_workflow_runtime()

    console.console.print(f"\n[bold]Running workflow:[/bold] {workflow_id} ({repo})\n")
    exec_res = runtime.execute(repo, workflow_id)

    status_color = "green" if exec_res.status.value == "SUCCESS" else "red"
    console.console.print(f"  ● Status: [bold {status_color}]{exec_res.status.value}[/bold {status_color}]")
    console.console.print(f"  ● Duration: {exec_res.started_at} to {exec_res.completed_at}")
    console.console.print(f"  ● Tasks:")
    for t in exec_res.task_results:
        err = f" (Error: {t.get('error')})" if t.get("error") else ""
        console.console.print(f"    - Task [bold]{t.get('task_id', 'error')}[/bold] ➔ {t.get('status')}{err}")


@app.command(name="list")
def list_workflows():
    """List all registered automation workflows."""
    console = container.context.console
    runtime = container.get_workflow_runtime()

    wfs = runtime.list()
    console.console.print("\n[bold]Registered Automation Workflows:[/bold]\n")
    if not wfs:
        console.console.print("  [yellow]No workflows registered.[/yellow]")
    else:
        for w in wfs:
            status = "enabled" if w.enabled else "disabled"
            console.console.print(f"  ● [bold]{w.name}[/bold] ({w.id}) [{status}]")
            console.console.print(f"    Description: {w.description}")


@app.command(name="show")
def show_workflow(
    workflow_id: str = typer.Argument(..., help="Workflow ID."),
):
    """Show details of a specific workflow DAG."""
    console = container.context.console
    runtime = container.get_workflow_runtime()

    matched = None
    for w in runtime.list():
        if w.id == workflow_id:
            matched = w
            break

    if not matched:
        console.console.print(f"  [red]Workflow not found: {workflow_id}[/red]")
    else:
        console.console.print(f"\n[bold magenta]Workflow: {matched.name} ({matched.id})[/bold magenta]")
        console.console.print(f"  Description: {matched.description}")
        console.console.print(f"  Version:     {matched.version}")
        console.console.print(f"  Tasks ({len(matched.tasks)}):")
        for t in matched.tasks:
            deps = f" [depends on {', '.join(t.depends_on)}]" if t.depends_on else ""
            console.console.print(f"    - [bold]{t.id}[/bold] via {t.provider} action {t.action}{deps}")


@app.command(name="stats")
def stats_workflow(
    repo: str = typer.Argument(..., help="Repository name."),
):
    """Show workflow engine stats."""
    console = container.context.console
    runtime = container.get_workflow_runtime()

    s = runtime.statistics(repo)
    console.console.print(f"\n[bold]Workflow Engine Statistics: {repo}[/bold]")
    console.console.print(f"  Total Workflows:   {s.get('total_workflows')}")
    console.console.print(f"  Enabled Workflows: {s.get('enabled_workflows')}")


@app.command(name="explain")
def explain_workflow(
    workflow_id: str = typer.Argument(..., help="Workflow ID."),
):
    """Explain last execution diagnostics and history timings."""
    console = container.context.console
    runtime = container.get_workflow_runtime()

    history = runtime.explain(workflow_id)
    console.console.print(f"\n[bold magenta]Workflow Execution History: {workflow_id}[/bold magenta]")
    if not history:
        console.console.print("  [yellow]No execution history stored yet. Run workflow first.[/yellow]")
    else:
        for entry in history:
            console.console.print(f"  ● Started: {entry.get('started_at')} ➔ {entry.get('status')}")
            console.console.print(f"    Diagnostics: {entry.get('diagnostics')}")
