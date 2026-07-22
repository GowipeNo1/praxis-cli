"""PolicyProvider Protocol interface."""
from typing import List, Protocol

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract


class PolicyProvider(Protocol):
    provider_name: str

    def evaluate_rule(
        self,
        repo_name: str,
        rule: RuleContract,
        runtime: KnowledgeRuntime,
    ) -> List[ViolationContract]:
        """Evaluate a specific rule against KnowledgeRuntime."""
        ...
