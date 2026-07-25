"""HistoryService — runs the git-history scanner and manages the quality gate."""
from __future__ import annotations

from surfaces.cli.core.paths import flatten_repo_slug
from pathlib import Path
from typing import List, Tuple

from surfaces.cli.core.git import GitProvider
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.core.errors import RepositoryNotFoundError, CLIError
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.history.git_history import GitHistoryScanner, HistoryStats
from surfaces.cli.runtime.history.quality_gate import (
    GateResult,
    score_reviews,
    write_review_sheet,
)


class HistoryService:
    def __init__(self, repo_repository: RepositoryRepository, review_dir: Path):
        self._repos = repo_repository
        self._review_dir = review_dir

    def _sheet_path(self, repo_name: str) -> Path:
        return self._review_dir / f"{flatten_repo_slug(repo_name)}.jsonl"

    def scan(self, repo_name: str, max_commits: int = 2000) -> Tuple[List[ClaimContract], HistoryStats]:
        """Mine a registered repository's git history into claims."""
        if not self._repos.exists(repo_name):
            raise RepositoryNotFoundError(f"Repository '{repo_name}' is not registered.")
        contract = self._repos.load(repo_name)
        path = Path(contract.path)
        git = GitProvider(str(path))
        if not git.is_git_repository():
            raise CLIError(f"'{repo_name}' at {path} is not a git repository.", exit_code=6)

        scanner = GitHistoryScanner(git, repo_name, max_commits=max_commits)
        claims = scanner.scan()
        return claims, scanner.stats

    def write_review(self, repo_name: str, claims: List[ClaimContract]) -> Path:
        path = self._sheet_path(repo_name)
        write_review_sheet(claims, path)
        return path

    def gate(self, repo_name: str) -> GateResult:
        return score_reviews(self._sheet_path(repo_name))

    def sheet_path(self, repo_name: str) -> Path:
        return self._sheet_path(repo_name)
