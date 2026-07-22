"""EventResult data model."""
from dataclasses import dataclass, asdict
from typing import Any, Dict, List


@dataclass
class EventResult:
    status: str
    duration: int
    handlers: List[Dict[str, Any]]
    diagnostics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
