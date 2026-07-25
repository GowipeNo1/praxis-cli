"""PolicyEvaluator evaluates policy rules using KnowledgeRuntime."""
from dataclasses import replace
from typing import List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicyContract
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
from surfaces.cli.runtime.policy.registry import PolicyRegistry
from surfaces.cli.core.errors import RuleEvaluationError


class PolicyEvaluator:
    def __init__(self, registry: PolicyRegistry) -> None:
        self._registry = registry

    def evaluate(
        self,
        repo_name: str,
        policy: PolicyContract,
        runtime: KnowledgeRuntime,
    ) -> List[ViolationContract]:
        violations = []
        for rule in policy.rules:
            try:
                provider = self._registry.get(rule.category)
                rule_violations = provider.evaluate_rule(repo_name, rule, runtime)
                # propagate policy_id & severity without mutating the
                # provider's instances (immutability rule) — return new copies.
                violations.extend(
                    replace(v, policy_id=policy.id, severity=policy.severity)
                    for v in rule_violations
                )
            except Exception as e:
                raise RuleEvaluationError(f"Failed to evaluate rule {rule.id}: {e}")
        return violations
