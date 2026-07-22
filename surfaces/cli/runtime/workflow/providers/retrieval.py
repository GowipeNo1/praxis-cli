"""RetrievalWorkflowProvider runs retrieval queries in workflow runs."""
from typing import Any, Dict

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime
from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract


class RetrievalWorkflowProvider:
    provider_name: str = "retrieval"

    def execute_task(
        self,
        repo_name: str,
        action: str,
        params: Dict[str, Any],
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
    ) -> Dict[str, Any]:
        if action == "query":
            q_str = params.get("query", "auth")
            q = QueryContract(query=q_str, max_results=params.get("max_results", 5))
            context = runtime.retrieve(repo_name, q)
            return {
                "query": q_str,
                "matches": len(context.results),
            }
        return {}
