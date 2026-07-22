from dataclasses import dataclass, asdict
from typing import Dict, Any

@dataclass
class ConfigContract:
    version: str = "0.1.0"
    workspace_path: str = "~/.praxis/workspace"
    active_workspace: str = "default"
    logging_level: str = "INFO"
    telemetry_enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConfigContract":
        valid_keys = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)
