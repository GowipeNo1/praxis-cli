"""PolicyRegistry registers category-based policy providers."""
from typing import Dict

from surfaces.cli.runtime.policy.contracts.rule_contract import RuleCategory
from surfaces.cli.runtime.policy.provider import PolicyProvider


class PolicyRegistry:
    def __init__(self) -> None:
        self._providers: Dict[RuleCategory, PolicyProvider] = {}

    def register(self, category: RuleCategory, provider: PolicyProvider) -> None:
        self._providers[category] = provider

    def get(self, category: RuleCategory) -> PolicyProvider:
        if category not in self._providers:
            raise KeyError(f"No policy provider registered for category: {category.value}")
        return self._providers[category]


def build_default_registry() -> PolicyRegistry:
    from surfaces.cli.runtime.policy.providers.architecture import ArchitecturePolicyProvider
    from surfaces.cli.runtime.policy.providers.security import SecurityPolicyProvider
    from surfaces.cli.runtime.policy.providers.dependency import DependencyPolicyProvider
    from surfaces.cli.runtime.policy.providers.documentation import DocumentationPolicyProvider
    from surfaces.cli.runtime.policy.providers.configuration import ConfigurationPolicyProvider

    reg = PolicyRegistry()
    reg.register(RuleCategory.ARCHITECTURE, ArchitecturePolicyProvider())
    reg.register(RuleCategory.SECURITY, SecurityPolicyProvider())
    reg.register(RuleCategory.DEPENDENCY, DependencyPolicyProvider())
    reg.register(RuleCategory.DOCUMENTATION, DocumentationPolicyProvider())
    reg.register(RuleCategory.CONFIGURATION, ConfigurationPolicyProvider())
    # Style is evaluated by architecture provider as fallback
    reg.register(RuleCategory.STYLE, ArchitecturePolicyProvider())
    return reg
