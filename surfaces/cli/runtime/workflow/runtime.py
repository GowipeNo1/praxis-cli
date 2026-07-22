"""WorkflowRuntime OS API automation orchestrator."""
from typing import Any, Dict, List

from surfaces.cli.runtime.workflow.contracts.execution_contract import ExecutionContract
from surfaces.cli.runtime.services.workflow_service import WorkflowService


class WorkflowRuntime:
    def __init__(self, service: WorkflowService) -> None:
        self._service = service
        self._last_diagnostics: Dict[str, Any] = {}

    def execute(self, repo_name: str, workflow_id: str) -> ExecutionContract:
        res = self._service.run_workflow(repo_name, workflow_id)
        self._last_diagnostics = res.diagnostics
        return res

    def list(self) -> List[Any]:
        return self._service._store.list_workflows()

    def statistics(self, repo_name: str) -> Dict[str, Any]:
        wfs = self.list()
        return {
            "total_workflows": len(wfs),
            "enabled_workflows": sum(1 for w in wfs if w.enabled),
        }

    def explain(self, workflow_id: str) -> List[Dict[str, Any]]:
        # Explain execution timing history
        return self._service._store.load_executions(workflow_id)

    def diagnostics(self) -> Dict[str, Any]:
        return self._last_diagnostics
