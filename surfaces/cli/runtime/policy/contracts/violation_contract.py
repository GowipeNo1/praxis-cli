"""ViolationContract represents a rule violation."""
from dataclasses import dataclass, asdict
from typing import List

from surfaces.cli.runtime.policy.contracts.policy_contract import PolicySeverity


@dataclass
class ViolationContract:
    policy_id: str
    rule_id: str
    uri: str
    evidence_ids: List[str]
    severity: PolicySeverity
    message: str

    def to_dict(self) -> dict:
        return asdict(self)
