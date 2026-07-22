"""SecurityPolicyProvider — checks for secrets & password patterns via index search."""
import re
from typing import List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicySeverity
from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract


class SecurityPolicyProvider:
    provider_name: str = "security"

    def evaluate_rule(
        self,
        repo_name: str,
        rule: RuleContract,
        runtime: KnowledgeRuntime,
    ) -> List[ViolationContract]:
        violations = []
        # Example expression: "search_for: secret" or "search_for: password"
        expr = rule.expression.strip()
        if expr.startswith("search_for:"):
            term = expr.replace("search_for:", "").strip()
            
            # Query the retrieval runtime for evidence matches
            q = QueryContract(query=term, max_results=10)
            context = runtime.retrieve(repo_name, q)

            for r in context.results:
                violations.append(ViolationContract(
                    policy_id="",
                    rule_id=rule.id,
                    uri=r.uri,
                    evidence_ids=[],
                    severity=PolicySeverity.INFO,
                    message=f"Possible secret pattern matched: {r.uri}",
                ))
        return violations
