"""PolicyParser handles JSON and YAML policy files loading."""
import json
import yaml
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.policy.contracts.policy_contract import PolicyContract, PolicySeverity
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract, RuleCategory
from surfaces.cli.core.errors import PolicyValidationError


class PolicyParser:
    def parse_file(self, file_path: Path) -> PolicyContract:
        if not file_path.exists():
            raise PolicyValidationError(f"Policy file not found: {file_path}")

        suffix = file_path.suffix.lower()
        try:
            content = file_path.read_text(encoding="utf-8")
            if suffix == ".json":
                data = json.loads(content)
            elif suffix in (".yaml", ".yml"):
                data = yaml.safe_load(content)
            else:
                raise PolicyValidationError(f"Unsupported policy file extension: {suffix}")
        except Exception as e:
            raise PolicyValidationError(f"Failed to parse policy file {file_path}: {e}")

        return self.parse_dict(data)

    def parse_dict(self, data: Dict[str, Any]) -> PolicyContract:
        required_keys = {"id", "name", "description", "severity", "rules"}
        missing = required_keys - set(data.keys())
        if missing:
            raise PolicyValidationError(f"Missing required policy fields: {missing}")

        rules = []
        for rdata in data["rules"]:
            if not isinstance(rdata, dict) or not {"id", "expression", "category"}.issubset(rdata.keys()):
                raise PolicyValidationError("Invalid rule definition schema")
            
            try:
                cat = RuleCategory(rdata["category"].upper())
            except ValueError:
                raise PolicyValidationError(f"Invalid rule category: {rdata['category']}")

            rules.append(RuleContract(
                id=rdata["id"],
                expression=rdata["expression"],
                category=cat,
                metadata=rdata.get("metadata", {}),
            ))

        try:
            sev = PolicySeverity(data["severity"].upper())
        except ValueError:
            raise PolicyValidationError(f"Invalid policy severity: {data['severity']}")

        return PolicyContract(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            rules=rules,
            severity=sev,
            enabled=data.get("enabled", True),
        )
