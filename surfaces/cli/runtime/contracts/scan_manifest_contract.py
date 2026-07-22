from dataclasses import dataclass, asdict, field
from typing import Any, Dict, List

from surfaces.cli.runtime.contracts.file_contract import FileContract


@dataclass
class ScanManifestContract:
    """Versioned inventory produced by a single repository scan run."""
    repository: str
    scan_version: str
    generated_at: str
    files: List[FileContract]
    total_files: int
    total_size: int            # Bytes — sum of all included file sizes
    languages: Dict[str, int]  # language_name -> file count

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # asdict already recursively converts FileContract dataclasses
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScanManifestContract":
        d = dict(data)
        raw_files = d.pop("files", [])
        files = [FileContract.from_dict(f) for f in raw_files]
        valid = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(files=files, **valid)
