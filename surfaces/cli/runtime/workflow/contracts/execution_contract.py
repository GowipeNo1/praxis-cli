"""ExecutionContract and ExecutionStatus enum."""
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Any, Dict, List


class ExecutionStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


@dataclass
class ExecutionContract:
    workflow_id: str
    status: ExecutionStatus
    started_at: str
    completed_at: str
    task_results: List[Dict[str, Any]]
    diagnostics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
