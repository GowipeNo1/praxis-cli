"""DependencyPolicyProvider — checks imports for disallowed packages."""
import re
from typing import List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicySeverity


class DependencyPolicyProvider:
    provider_name: str = "dependency"

    def evaluate_rule(
        self,
        repo_name: str,
        rule: RuleContract,
        runtime: KnowledgeRuntime,
    ) -> List[ViolationContract]:
        violations = []
        try:
            graph = runtime.graph(repo_name)
        except Exception:
            return []

        # Example expression: "forbidden_dependency: urllib3"
        expr = rule.expression.strip()
        if expr.startswith("forbidden_dependency:"):
            pkg = expr.replace("forbidden_dependency:", "").strip()

            for edge in graph.edges.values():
                if edge.relationship.value == "imports" and re.search(pkg, edge.target):
                    violations.append(ViolationContract(
                        policy_id="",
                        rule_id=rule.id,
                        uri=edge.source,
                        evidence_ids=[edge.target],
                        severity=PolicySeverity.INFO,
                        message=f"Disallowed dependency package matched: {edge.target} imported by {edge.source}",
                    ))
        return violations
