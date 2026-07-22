"""WorkflowContract data model."""
from dataclasses import dataclass, field
from typing import List

from surfaces.cli.runtime.workflow.contracts.task_contract import TaskContract


@dataclass
class WorkflowContract:
    id: str
    name: str
    description: str
    tasks: List[TaskContract]
    enabled: bool = True
    version: str = "1.0.0"
