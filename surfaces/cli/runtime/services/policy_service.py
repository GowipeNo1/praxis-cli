"""PolicyService coordinates deterministic policy execution and incremental checks."""
import time
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.stores.policy_store import PolicyStore
from surfaces.cli.runtime.policy.evaluator import PolicyEvaluator
from surfaces.cli.runtime.policy.registry import build_default_registry
from surfaces.cli.runtime.policy.contracts.evaluation_contract import EvaluationContract


class PolicyService:
    def __init__(self, runtime: KnowledgeRuntime, workspace_dir: Path) -> None:
        self._runtime = runtime
        self._store = PolicyStore(workspace_dir)
        self._registry = build_default_registry()
        self._evaluator = PolicyEvaluator(self._registry)

    def execute_policies(self, repo_name: str, force: bool = False) -> List[EvaluationContract]:
        t_start = time.perf_counter()

        # 1. Fetch graph checksum for incremental skip check
        checksum = "00000000"
        try:
            manifest = self._runtime.indexes(repo_name)
            checksum = manifest.checksum
        except Exception:
            pass

        # 2. Check cache
        if not force:
            cached = self._store.load_cached_report(repo_name, checksum)
            if cached is not None:
                # Mock return from cached deserialization
                from surfaces.cli.runtime.policy.parser import PolicyParser
                parser = PolicyParser()
                res = []
                for item in cached:
                    # Resolve policy mock properties
                    p = self._find_policy_by_id(item["policy_id"])
                    if p:
                        from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
                        violations = [ViolationContract(**v) for v in item["violations"]]
                        res.append(EvaluationContract(
                            policy=p,
                            passed=item["passed"],
                            violations=violations,
                            statistics=item["statistics"],
                            diagnostics=item["diagnostics"],
                        ))
                return res

        # 3. Normal evaluation
        policies = self._store.list_policies()
        results = []
        violations_count = 0

        for policy in policies:
            if not policy.enabled:
                continue

            v_list = self._evaluator.evaluate(repo_name, policy, self._runtime)
            violations_count += len(v_list)
            
            stats = {
                "rules_evaluated": len(policy.rules),
                "violations_found": len(v_list),
            }
            results.append(EvaluationContract(
                policy=policy,
                passed=len(v_list) == 0,
                violations=v_list,
                statistics=stats,
                diagnostics={},
            ))

        t_duration = int((time.perf_counter() - t_start) * 1000)
        
        diag = {
            "policies": len(policies),
            "rules": sum(len(p.rules) for p in policies if p.enabled),
            "violations": violations_count,
            "duration_ms": t_duration,
        }

        # Inject diagnostics
        for r in results:
            r.diagnostics = diag

        # Persist
        self._store.persist_results(repo_name, results, diag, checksum)

        return results

    def _find_policy_by_id(self, policy_id: str) -> Any:
        for p in self._store.list_policies():
            if p.id == policy_id:
                return p
        return None
