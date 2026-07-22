from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional

@dataclass
class RepositoryContract:
    id: str
    name: str
    path: str
    branch: str
    remote: Optional[str]
    registered_at: str
    last_sync: Optional[str]
    status: str          # healthy | missing | detached | dirty | disabled
    enabled: bool = True
    default_branch: Optional[str] = None
    commit: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RepositoryContract":
        valid = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in data.items() if k in valid})
