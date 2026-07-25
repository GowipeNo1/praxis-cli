from dataclasses import dataclass, asdict, field
from typing import Dict, Any

from surfaces.cli.services.update_service import current_version

@dataclass
class ConfigContract:
    # The installed package's version, not a hardcoded literal — `config list` prints
    # this, and a stale constant here reported a version that was never shipped.
    version: str = field(default_factory=current_version)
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
