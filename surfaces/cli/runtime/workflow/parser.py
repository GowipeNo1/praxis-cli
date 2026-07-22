"""WorkflowParser parses JSON and YAML workflow definitions."""
import json
import yaml
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.workflow.contracts.workflow_contract import WorkflowContract
from surfaces.cli.runtime.workflow.contracts.task_contract import TaskContract
from surfaces.cli.core.errors import WorkflowValidationError


class WorkflowParser:
    def parse_file(self, file_path: Path) -> WorkflowContract:
        if not file_path.exists():
            raise WorkflowValidationError(f"Workflow file not found: {file_path}")

        suffix = file_path.suffix.lower()
        try:
            content = file_path.read_text(encoding="utf-8")
            if suffix == ".json":
                data = json.loads(content)
            elif suffix in (".yaml", ".yml"):
                data = yaml.safe_load(content)
            else:
                raise WorkflowValidationError(f"Unsupported workflow file extension: {suffix}")
        except Exception as e:
            raise WorkflowValidationError(f"Failed to parse workflow file {file_path}: {e}")

        return self.parse_dict(data)

    def parse_dict(self, data: Dict[str, Any]) -> WorkflowContract:
        required_keys = {"id", "name", "description", "tasks"}
        missing = required_keys - set(data.keys())
        if missing:
            raise WorkflowValidationError(f"Missing required workflow fields: {missing}")

        tasks = []
        for tdata in data["tasks"]:
            if not isinstance(tdata, dict) or not {"id", "provider", "action"}.issubset(tdata.keys()):
                raise WorkflowValidationError("Invalid task definition schema")
            
            tasks.append(TaskContract(
                id=tdata["id"],
                provider=tdata["provider"],
                action=tdata["action"],
                depends_on=tdata.get("depends_on", []),
                parameters=tdata.get("parameters", {}),
            ))

        return WorkflowContract(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            tasks=tasks,
            enabled=data.get("enabled", True),
            version=data.get("version", "1.0.0"),
        )
