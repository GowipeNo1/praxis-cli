"""PolicyRuntime OS API interface."""
from typing import Any, Dict, List

from surfaces.cli.runtime.policy.contracts.evaluation_contract import EvaluationContract
from surfaces.cli.runtime.services.policy_service import PolicyService


class PolicyRuntime:
    def __init__(self, service: PolicyService) -> None:
        self._service = service
        self._last_diagnostics: Dict[str, Any] = {}

    def evaluate(self, repo_name: str, force: bool = False) -> List[EvaluationContract]:
        res = self._service.execute_policies(repo_name, force)
        if res:
            self._last_diagnostics = res[0].diagnostics
        return res

    def list_policies(self) -> List[Any]:
        return self._service._store.list_policies()

    def statistics(self, repo_name: str) -> Dict[str, Any]:
        policies = self.list_policies()
        return {
            "total_policies": len(policies),
            "rules_count": sum(len(p.rules) for p in policies),
            "enabled_count": sum(1 for p in policies if p.enabled),
        }

    def diagnostics(self) -> Dict[str, Any]:
        return self._last_diagnostics
