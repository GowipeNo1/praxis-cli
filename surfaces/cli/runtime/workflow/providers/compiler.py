"""CompilerWorkflowProvider scans repository indexes."""
from typing import Any, Dict

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime


class CompilerWorkflowProvider:
    provider_name: str = "compiler"

    def execute_task(
        self,
        repo_name: str,
        action: str,
        params: Dict[str, Any],
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
    ) -> Dict[str, Any]:
        if action == "scan":
            try:
                idx = runtime.indexes(repo_name)
                files = len(idx.statistics.get("files", []))
            except Exception:
                files = 0
            return {
                "action": "scan",
                "files_scanned": files,
            }
        return {}
