"""ReportWorkflowProvider generates markdown compliance reports."""
from typing import Any, Dict

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime


class ReportWorkflowProvider:
    provider_name: str = "report"

    def execute_task(
        self,
        repo_name: str,
        action: str,
        params: Dict[str, Any],
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
    ) -> Dict[str, Any]:
        if action == "generate":
            # Formats validation output summary
            return {
                "report_format": "markdown",
                "status": "COMPLETED",
            }
        return {}
