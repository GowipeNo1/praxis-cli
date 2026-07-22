"""ConfigurationPolicyProvider — verifies config variables compliance."""
from typing import List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicySeverity


class ConfigurationPolicyProvider:
    provider_name: str = "configuration"

    def evaluate_rule(
        self,
        repo_name: str,
        rule: RuleContract,
        runtime: KnowledgeRuntime,
    ) -> List[ViolationContract]:
        violations = []
        try:
            manifest = runtime.indexes(repo_name)
        except Exception:
            return []

        # Example expression: "require_config: debug"
        expr = rule.expression.strip()
        if expr.startswith("require_config:"):
            key = expr.replace("require_config:", "").strip()
            
            # Scan manifest configuration metadata
            metadata_res = manifest.statistics.get("metadata", {})
            if key not in metadata_res:
                # Add violation
                violations.append(ViolationContract(
                    policy_id="",
                    rule_id=rule.id,
                    uri=f"praxis://workspace/config/{repo_name}",
                    evidence_ids=[],
                    severity=PolicySeverity.INFO,
                    message=f"Required configuration key missing: {key}",
                ))
        return violations
