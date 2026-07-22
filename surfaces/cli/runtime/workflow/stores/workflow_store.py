"""WorkflowStore loads workflows and logs execution histories."""
import json
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.workflow.parser import WorkflowParser
from surfaces.cli.runtime.workflow.contracts.workflow_contract import WorkflowContract
from surfaces.cli.runtime.workflow.contracts.execution_contract import ExecutionContract


class WorkflowStore:
    def __init__(self, workspace_dir: Path) -> None:
        self._workspace_dir = workspace_dir
        self._workflows_dir = workspace_dir / "workflows"
        self._executions_dir = workspace_dir / "executions"
        self._parser = WorkflowParser()

    def list_workflows(self) -> List[WorkflowContract]:
        self._workflows_dir.mkdir(parents=True, exist_ok=True)
        workflows = []
        for path in self._workflows_dir.glob("*"):
            if path.suffix.lower() in (".json", ".yaml", ".yml"):
                try:
                    workflows.append(self._parser.parse_file(path))
                except Exception:
                    pass
        return workflows

    def save_workflow(self, name: str, data: dict) -> None:
        self._workflows_dir.mkdir(parents=True, exist_ok=True)
        dest = self._workflows_dir / f"{name}.json"
        with open(dest, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    def persist_execution(self, exec_contract: ExecutionContract) -> None:
        self._executions_dir.mkdir(parents=True, exist_ok=True)
        # Use timestamp-based execution identifier
        dest = self._executions_dir / f"{exec_contract.workflow_id}_{exec_contract.started_at.replace(':', '-')}.json"
        with open(dest, "w", encoding="utf-8") as fh:
            json.dump(exec_contract.to_dict(), fh, indent=2)

    def load_executions(self, workflow_id: str) -> List[Dict[str, Any]]:
        self._executions_dir.mkdir(parents=True, exist_ok=True)
        hist = []
        for path in self._executions_dir.glob(f"{workflow_id}_*.json"):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    hist.append(json.load(fh))
            except Exception:
                pass
        return hist
