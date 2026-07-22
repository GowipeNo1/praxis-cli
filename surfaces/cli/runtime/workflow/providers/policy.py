"""PolicyWorkflowProvider runs policies checks in workflow runs."""
from typing import Any, Dict

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime


class PolicyWorkflowProvider:
    provider_name: str = "policy"

    def execute_task(
        self,
        repo_name: str,
        action: str,
        params: Dict[str, Any],
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
    ) -> Dict[str, Any]:
        if action == "evaluate":
            evals = policy_runtime.evaluate(repo_name, force=params.get("force", False))
            return {
                "policies_checked": len(evals),
                "violations": sum(len(e.violations) for e in evals),
            }
        return {}
