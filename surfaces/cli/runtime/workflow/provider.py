"""WorkflowProvider Protocol interface."""
from typing import Dict, Any, Protocol

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime


class WorkflowProvider(Protocol):
    provider_name: str

    def execute_task(
        self,
        repo_name: str,
        action: str,
        params: Dict[str, Any],
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
    ) -> Dict[str, Any]:
        """Execute a predefined task action."""
        ...
