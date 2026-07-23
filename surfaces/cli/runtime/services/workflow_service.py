"""WorkflowService orchestrates workflow execution DAGs."""
import datetime
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime
from surfaces.cli.runtime.workflow.stores.workflow_store import WorkflowStore
from surfaces.cli.runtime.workflow.executor import WorkflowExecutor
from surfaces.cli.runtime.workflow.registry import build_default_registry
from surfaces.cli.runtime.workflow.contracts.execution_contract import ExecutionContract, ExecutionStatus
from surfaces.cli.core.errors import WorkflowRuntimeError


class WorkflowService:
    def __init__(
        self,
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
        workspace_dir: Path,
    ) -> None:
        self._runtime = runtime
        self._policy_runtime = policy_runtime
        self._store = WorkflowStore(workspace_dir)
        self._registry = build_default_registry()
        self._executor = WorkflowExecutor(self._registry)

    def run_workflow(self, repo_name: str, workflow_id: str) -> ExecutionContract:
        workflow = self._find_workflow_by_id(workflow_id)
        if not workflow:
            raise WorkflowRuntimeError(f"Workflow not found: {workflow_id}")

        started_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        
        try:
            task_res = self._executor.execute(repo_name, workflow, self._runtime, self._policy_runtime)
            status = ExecutionStatus.SUCCESS
        except Exception as e:
            task_res = [{"error": str(e)}]
            status = ExecutionStatus.FAILED

        completed_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

        diag = {
            "workflow": workflow.id,
            "tasks": len(workflow.tasks),
            "completed": sum(1 for t in task_res if t.get("status") == "SUCCESS"),
            "failed": sum(1 for t in task_res if t.get("status") == "FAILED"),
        }

        exec_contract = ExecutionContract(
            workflow_id=workflow_id,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            task_results=task_res,
            diagnostics=diag,
        )

        self._store.persist_execution(exec_contract)
        return exec_contract

    def _find_workflow_by_id(self, workflow_id: str) -> Any:
        for w in self._store.list_workflows():
            if w.id == workflow_id:
                return w
        return None
