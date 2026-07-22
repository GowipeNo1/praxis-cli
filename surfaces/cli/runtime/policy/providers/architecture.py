"""ArchitecturePolicyProvider — verifies layout & imports constraints via Graph API."""
import re
from typing import List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicySeverity


class ArchitecturePolicyProvider:
    provider_name: str = "architecture"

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

        # Example expression: "forbidden_imports: surfaces.cli -> core.company_brain"
        expr = rule.expression.strip()
        if expr.startswith("forbidden_imports:"):
            parts = expr.replace("forbidden_imports:", "").split("->")
            if len(parts) == 2:
                src_pat = parts[0].strip()
                tgt_pat = parts[1].strip()

                for edge in graph.edges.values():
                    if edge.relationship.value in ("calls", "imports", "inherits", "references"):
                        if re.search(src_pat, edge.source) and re.search(tgt_pat, edge.target):
                            violations.append(ViolationContract(
                                policy_id="",
                                rule_id=rule.id,
                                uri=edge.source,
                                evidence_ids=[edge.target],
                                severity=PolicySeverity.INFO,
                                message=f"Forbidden import match: {edge.source} imports {edge.target}",
                            ))
        return violations
