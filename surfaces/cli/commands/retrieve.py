"""CLI adapter for praxis serve <subcommand>."""
import typer
from surfaces.cli.app import container
from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract

app = typer.Typer(help="Serve context and structured search indexes.")


@app.command(name="serve")
def serve(
    repo: str = typer.Argument(..., help="Repository name to query."),
    query: str = typer.Argument(..., help="Retrieval search query string."),
    max_results: int = typer.Option(5, "--max", "-m", help="Max search results to serve."),
):
    """Retrieve evidence-backed search context for a natural language query."""
    console = container.context.console
    runtime = container.get_knowledge_runtime()

    console.console.print(f"\n[bold]Serving query context for:[/bold] \'{query}\' ({repo})\n")
    
    contract = QueryContract(query=query, max_results=max_results)
    context = runtime.retrieve(repo, contract)

    if not context.results:
        console.console.print("  [yellow]No results matched.[/yellow]")
    else:
        console.success(f"Served {len(context.results)} ranked contexts:")
        for r in context.results:
            console.console.print(f"  [bold green]{r.score:>6}[/bold green] [bold]{r.uri}[/bold] (via {r.source})")
            console.console.print(f"    Evidence: {r.evidence}")


@app.command(name="explain")
def explain(
    repo: str = typer.Argument(..., help="Repository name."),
    query: str = typer.Argument(..., help="Query string."),
):
    """Explain which providers ran, how many duplicates were dropped, and timings."""
    console = container.context.console
    runtime = container.get_knowledge_runtime()

    contract = QueryContract(query=query)
    context = runtime.retrieve(repo, contract)
    diag = context.diagnostics

    console.console.print(f"\n[bold magenta]Retrieval Explanation: {query}[/bold magenta]")
    console.console.print(f"  [bold]Providers Used:[/bold]     {diag['providers_used']}")
    console.console.print(f"  [bold]Duplicates Removed:[/bold] {diag['duplicates_removed']}")
    console.console.print(f"  [bold]Retrieval Time:[/bold]     {diag['retrieval_time_ms']} ms")
    console.console.print(f"  [bold]Ranking Time:[/bold]       {diag['ranking_time_ms']} ms")
    console.console.print(f"  [bold]Total Time:[/bold]         {diag['total_time_ms']} ms")


@app.command(name="stats")
def stats(
    repo: str = typer.Argument(..., help="Repository name."),
):
    """Serve serving-level statistics."""
    console = container.context.console
    runtime = container.get_knowledge_runtime()

    statistics = runtime.statistics(repo)
    console.console.print(f"\n[bold]Serving Runtime Statistics: {repo}[/bold]")
    console.console.print(f"  [bold]Index Stats:[/bold] {statistics.get('index')}")
    console.console.print(f"  [bold]Graph Stats:[/bold] {statistics.get('graph')}")
