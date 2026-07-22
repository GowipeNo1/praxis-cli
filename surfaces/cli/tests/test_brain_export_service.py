"""Tests for BrainExportService — orchestrates `praxis build` (Sprint 49-B)."""
import json
import subprocess

from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.git import GitProvider
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.brain.artifact import load_artifact
from surfaces.cli.runtime.compiler.registry import build_default_registry
from surfaces.cli.runtime.chunk.chunk_store import ChunkStore
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.services.brain_export_service import BrainExportService
from surfaces.cli.runtime.services.compiler_service import CompilerService
from surfaces.cli.runtime.services.history_service import HistoryService


def _register(repo_repository, name, path, enabled=True):
    repo_repository.register(RepositoryContract(
        id=name, name=name, path=str(path), branch="main", remote=None,
        registered_at="2026-01-01T00:00:00+00:00", last_sync=None,
        status="healthy", enabled=enabled,
    ))


def _write_knowledge(knowledge_dir, repo_name):
    knowledge_dir.mkdir(parents=True, exist_ok=True)
    entity = EntityContract(id=f"e-{repo_name}", name="Thing", kind="Class",
                             repository=repo_name, document="a.py", chunk="c1",
                             evidence_id="ev1", metadata={})
    claim = ClaimContract(id=f"c-{repo_name}", subject=repo_name, predicate="contains",
                           object="Thing", confidence=1.0, evidence="ev1", metadata={})
    payload = {
        "repository": repo_name, "workspace": "default", "generated_at": "2026-01-01T00:00:00+00:00",
        "entity_count": 1, "claim_count": 1, "relationship_count": 0,
        "entities": [entity.to_dict()], "claims": [claim.to_dict()], "relationships": [],
    }
    (knowledge_dir / f"{repo_name.lower()}.json").write_text(json.dumps(payload), encoding="utf-8")


def _make_git_repo_with_commits(path):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(path), capture_output=True, text=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(path), capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(path), capture_output=True)
    for i in range(6):
        (path / "hot.py").write_text(f"# v{i}", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=str(path), capture_output=True)
        subprocess.run(["git", "commit", "-m", f"edit {i}"], cwd=str(path), capture_output=True)


def _setup(tmp_path):
    repo_dir = tmp_path / "repositories"
    knowledge_dir = repo_dir / "knowledge"
    repo_repository = RepositoryRepository(repo_dir)
    chunk_store = ChunkStore(repo_dir / "chunks")
    compiler_service = CompilerService(repo_repository, chunk_store, build_default_registry(), knowledge_dir, "default")
    history_service = HistoryService(repo_repository, repo_dir / "history")
    brain_dir = tmp_path / "brain"
    service = BrainExportService(
        repo_repository, compiler_service, history_service, brain_dir,
        workspace_id="default", workspace_name="Default",
    )
    return service, repo_repository, knowledge_dir, brain_dir


class TestBrainExportService:
    def test_build_with_no_repos_produces_empty_brain(self, tmp_path):
        service, _, _, brain_dir = _setup(tmp_path)
        report = service.build()
        assert report.repositories_compiled == []
        assert (brain_dir / "manifest.json").exists()

    def test_uncompiled_repo_is_skipped(self, tmp_path):
        service, repo_repository, knowledge_dir, _ = _setup(tmp_path)
        repo_path = tmp_path / "repos" / "backend"
        repo_path.mkdir(parents=True)
        _register(repo_repository, "backend", repo_path)
        # no knowledge.json written for backend
        report = service.build()
        assert report.repositories_skipped == ["backend"]
        assert report.repositories_compiled == []

    def test_compiled_repo_without_git_history_still_builds(self, tmp_path):
        service, repo_repository, knowledge_dir, brain_dir = _setup(tmp_path)
        repo_path = tmp_path / "repos" / "backend"
        repo_path.mkdir(parents=True)  # not a git repo
        _register(repo_repository, "backend", repo_path)
        _write_knowledge(knowledge_dir, "backend")

        report = service.build()
        assert report.repositories_compiled == ["backend"]
        assert report.repositories_with_history == []
        brain = load_artifact(brain_dir)
        assert len(brain.entities) == 1

    def test_compiled_repo_with_git_history_gets_extra_claims(self, tmp_path):
        service, repo_repository, knowledge_dir, brain_dir = _setup(tmp_path)
        repo_path = tmp_path / "repos" / "backend"
        _make_git_repo_with_commits(repo_path)
        _register(repo_repository, "backend", repo_path)
        _write_knowledge(knowledge_dir, "backend")

        report = service.build()
        assert report.repositories_compiled == ["backend"]
        assert report.repositories_with_history == ["backend"]
        brain = load_artifact(brain_dir)
        # 1 compiler claim + at least 1 history claim (is_change_hotspot on hot.py)
        assert len(brain.claims) > 1
        assert any(c.predicate == "is_change_hotspot" for c in brain.claims)

    def test_disabled_repo_excluded(self, tmp_path):
        service, repo_repository, knowledge_dir, _ = _setup(tmp_path)
        repo_path = tmp_path / "repos" / "backend"
        repo_path.mkdir(parents=True)
        _register(repo_repository, "backend", repo_path, enabled=False)
        _write_knowledge(knowledge_dir, "backend")

        report = service.build()
        assert report.repositories_compiled == []
        assert report.repositories_skipped == []  # disabled repos are never even attempted

    def test_manifest_records_source_commit(self, tmp_path):
        service, repo_repository, knowledge_dir, brain_dir = _setup(tmp_path)
        repo_path = tmp_path / "repos" / "backend"
        _make_git_repo_with_commits(repo_path)
        _register(repo_repository, "backend", repo_path)
        _write_knowledge(knowledge_dir, "backend")

        report = service.build()
        sources = report.manifest.repositories
        assert len(sources) == 1
        assert sources[0].id == "backend"
        assert sources[0].source_commit  # non-empty SHA resolved live
