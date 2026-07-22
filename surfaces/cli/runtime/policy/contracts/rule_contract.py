"""RuleContract and RuleCategory enum."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict


class RuleCategory(str, Enum):
    ARCHITECTURE = "ARCHITECTURE"
    SECURITY = "SECURITY"
    DEPENDENCY = "DEPENDENCY"
    CONFIGURATION = "CONFIGURATION"
    DOCUMENTATION = "DOCUMENTATION"
    STYLE = "STYLE"


@dataclass
class RuleContract:
    id: str
    expression: str
    category: RuleCategory
    metadata: Dict[str, Any] = field(default_factory=dict)
