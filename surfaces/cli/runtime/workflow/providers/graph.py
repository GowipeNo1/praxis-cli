"""GraphWorkflowProvider refreshes Knowledge Graph."""
from typing import Any, Dict

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime


class GraphWorkflowProvider:
    provider_name: str = "graph"

    def execute_task(
        self,
        repo_name: str,
        action: str,
        params: Dict[str, Any],
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
    ) -> Dict[str, Any]:
        if action == "refresh":
            try:
                g = runtime.graph(repo_name)
                nodes = len(g.nodes)
            except Exception:
                nodes = 0
            return {
                "action": "refresh",
                "nodes_count": nodes,
            }
        return {}
