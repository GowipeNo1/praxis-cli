"""BrainStore — where a compiled brain is hosted.

Git is transport, not identity: callers depend on this Protocol, never on
git or GitHub directly. `GitHubBrainStore` is the first implementation;
GitLab/S3/a future hosted API can be added as new implementations without
touching `praxis push`/`praxis pull`/`praxis status`.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass
class PushResult:
    success: bool
    detail: str
    repo_url: str = ""


@dataclass
class PullResult:
    success: bool
    detail: str
    repo_url: str = ""


@dataclass
class StoreStatus:
    exists: bool
    accessible: bool
    detail: str
    repo_url: str = ""


@runtime_checkable
class BrainStore(Protocol):
    def push(self, workspace_id: str, brain_dir: Path, message: str) -> PushResult: ...

    def pull(self, workspace_id: str, dest: Path) -> PullResult: ...

    def status(self, workspace_id: str) -> StoreStatus: ...
