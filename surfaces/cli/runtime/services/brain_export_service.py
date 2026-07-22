"""BrainExportService — orchestrates `praxis build`.

Combines already-compiled knowledge (`praxis compile build`) with git-history
claims (Sprint 49-A, best-effort — a repo without accessible git history still
produces a brain, just without the beyond-checkout signal) and renders skills,
then serializes everything into the deterministic brain artifact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from surfaces.cli.core.errors import CompilerBuildError
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.contracts.brain_manifest_contract import (
    BrainManifestContract,
    RepositorySource,
)
from surfaces.cli.runtime.services.compiler_service import CompilerService
from surfaces.cli.runtime.services.history_service import HistoryService
from surfaces.cli.runtime.skills.renderer import render_decisions, render_skills


@dataclass
class BuildReport:
    manifest: BrainManifestContract
    repositories_compiled: List[str] = field(default_factory=list)
    repositories_skipped: List[str] = field(default_factory=list)
    repositories_with_history: List[str] = field(default_factory=list)


class BrainExportService:
    def __init__(
        self,
        repo_repository: RepositoryRepository,
        compiler_service: CompilerService,
        history_service: HistoryService,
        brain_dir: Path,
        workspace_id: str,
        workspace_name: str,
    ):
        self._repos = repo_repository
        self._compiler = compiler_service
        self._history = history_service
        self._brain_dir = brain_dir
        self._workspace_id = workspace_id
        self._workspace_name = workspace_name

    def build(self) -> BuildReport:
        entities, claims, relationships = [], [], []
        repo_sources: List[RepositorySource] = []
        compiled, skipped, with_history = [], [], []

        for repo in self._repos.list():
            if not repo.enabled:
                continue
            try:
                e, c, r = self._compiler.load_knowledge(repo.name)
            except CompilerBuildError:
                skipped.append(repo.name)
                continue

            entities += e
            claims += c
            relationships += r
            compiled.append(repo.name)

            history_claims = self._scan_history_best_effort(repo.name)
            if history_claims:
                claims += history_claims
                with_history.append(repo.name)

            repo_sources.append(
                RepositorySource(id=repo.name, source_commit=self._resolve_commit(repo))
            )

        skills = render_skills(entities, claims, relationships)
        decisions = render_decisions(entities)

        manifest = write_artifact(
            self._brain_dir,
            workspace_id=self._workspace_id,
            workspace_name=self._workspace_name,
            repositories=repo_sources,
            entities=entities,
            claims=claims,
            relationships=relationships,
            skills=skills,
            decisions=decisions,
        )
        return BuildReport(
            manifest=manifest,
            repositories_compiled=compiled,
            repositories_skipped=skipped,
            repositories_with_history=with_history,
        )

    def _scan_history_best_effort(self, repo_name: str) -> list:
        try:
            claims, _stats = self._history.scan(repo_name)
            return claims
        except Exception:
            # Git history is an enhancement (Sprint 49-A), not a hard build
            # dependency — a repo without accessible history still compiles.
            return []

    @staticmethod
    def _resolve_commit(repo) -> str:
        if repo.commit:
            return repo.commit
        try:
            from surfaces.cli.core.git import GitProvider
            return GitProvider(repo.path).current_commit()
        except Exception:
            return ""
