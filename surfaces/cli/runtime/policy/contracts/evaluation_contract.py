"""EvaluationContract wraps policy evaluation results."""
from dataclasses import dataclass, asdict
from typing import Any, Dict, List

from surfaces.cli.runtime.policy.contracts.policy_contract import PolicyContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract


@dataclass
class EvaluationContract:
    policy: PolicyContract
    passed: bool
    violations: List[ViolationContract]
    statistics: Dict[str, Any]
    diagnostics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "policy_id": self.policy.id,
            "passed": self.passed,
            "violations": [v.to_dict() for v in self.violations],
            "statistics": self.statistics,
            "diagnostics": self.diagnostics,
        }
