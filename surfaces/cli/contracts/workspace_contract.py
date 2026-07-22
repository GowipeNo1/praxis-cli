from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional

@dataclass
class WorkspaceContract:
    id: str
    name: str
    created_at: str
    updated_at: str
    version: str = "0.1.0"
    owner: Optional[str] = None
    repositories: List[str] = None
    company_brain: Optional[str] = None
    organization: Optional[str] = None
    scope: str = "personal"
    settings: Dict[str, Any] = None
    status: str = "active"

    def __post_init__(self):
        if self.repositories is None:
            self.repositories = []
        if self.settings is None:
            self.settings = {}

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkspaceContract":
        valid_keys = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)
