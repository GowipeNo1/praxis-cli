"""DocumentationPolicyProvider — checks for undocumented symbols."""
import re
from typing import List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicySeverity


class DocumentationPolicyProvider:
    provider_name: str = "documentation"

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

        # Example expression: "require_docstring: .*"
        expr = rule.expression.strip()
        if expr.startswith("require_docstring:"):
            pat = expr.replace("require_docstring:", "").strip()

            for node in graph.nodes.values():
                if re.search(pat, node.uri):
                    # Check node metadata docstring
                    doc = node.metadata.get("docstring", "")
                    if not doc or doc.strip() == "":
                        violations.append(ViolationContract(
                            policy_id="",
                            rule_id=rule.id,
                            uri=node.uri,
                            evidence_ids=[],
                            severity=PolicySeverity.INFO,
                            message=f"Missing documentation/docstring on symbol: {node.label}",
                        ))
        return violations
