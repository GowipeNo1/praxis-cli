"""PolicyContract and PolicySeverity enum."""
from dataclasses import dataclass, field
from enum import Enum
from typing import List

from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract


class PolicySeverity(str, Enum):
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class PolicyContract:
    id: str
    name: str
    description: str
    rules: List[RuleContract]
    severity: PolicySeverity
    enabled: bool = True
