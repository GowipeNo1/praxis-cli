"""PolicyStore — persists policies, reports, and diagnostics."""
from surfaces.cli.core.paths import flatten_repo_slug
import json
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.policy.parser import PolicyParser
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicyContract
from surfaces.cli.runtime.policy.contracts.evaluation_contract import EvaluationContract


class PolicyStore:
    def __init__(self, workspace_dir: Path) -> None:
        self._workspace_dir = workspace_dir
        self._policies_dir = workspace_dir / "policies"
        self._results_dir = workspace_dir / "results"
        self._parser = PolicyParser()

    def list_policies(self) -> List[PolicyContract]:
        self._policies_dir.mkdir(parents=True, exist_ok=True)
        policies = []
        for path in self._policies_dir.glob("*"):
            if path.suffix.lower() in (".json", ".yaml", ".yml"):
                try:
                    policies.append(self._parser.parse_file(path))
                except Exception:
                    pass
        return policies

    def save_policy(self, name: str, data: dict) -> None:
        self._policies_dir.mkdir(parents=True, exist_ok=True)
        dest = self._policies_dir / f"{name}.json"
        with open(dest, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    def persist_results(self, repo_name: str, results: List[EvaluationContract], diag: dict, checksum: str) -> None:
        self._results_dir.mkdir(parents=True, exist_ok=True)
        reports_dir = self._results_dir / "reports"
        diags_dir = self._results_dir / "diagnostics"
        reports_dir.mkdir(parents=True, exist_ok=True)
        diags_dir.mkdir(parents=True, exist_ok=True)

        report = {
            "checksum": checksum,
            "results": [r.to_dict() for r in results],
        }

        with open(reports_dir / f"{flatten_repo_slug(repo_name)}_report.json", "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)

        with open(diags_dir / f"{flatten_repo_slug(repo_name)}_diag.json", "w", encoding="utf-8") as fh:
            json.dump(diag, fh, indent=2)

    def load_cached_report(self, repo_name: str, checksum: str) -> List[Dict[str, Any]] | None:
        report_file = self._results_dir / "reports" / f"{flatten_repo_slug(repo_name)}_report.json"
        if not report_file.exists():
            return None
        try:
            with open(report_file, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                if data.get("checksum") == checksum:
                    return data.get("results")
        except Exception:
            pass
        return None
