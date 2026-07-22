"""TaskContract and TaskType enum."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List


class TaskType(str, Enum):
    RETRIEVAL = "RETRIEVAL"
    POLICY = "POLICY"
    GRAPH = "GRAPH"
    INDEX = "INDEX"
    COMPILER = "COMPILER"
    REPORT = "REPORT"


@dataclass
class TaskContract:
    id: str
    provider: str
    action: str
    depends_on: List[str] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
