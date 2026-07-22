"""Tests for CompilerService and CLI commands — Sprint 36."""
import pytest
from pathlib import Path

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.contracts.evidence_contract import EvidenceContract
from surfaces.cli.runtime.chunk.chunk_store import ChunkStore
from surfaces.cli.runtime.compiler.registry import build_default_registry
from surfaces.cli.runtime.services.compiler_service import CompilerService
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError, ChunkBuildError, CompilerBuildError,
)


def make_chunk(path="src/main.py", lang="python") -> ChunkContract:
    return ChunkContract(
        id="c1", document_id="d1", workspace="default", repository="backend",
        path=path, language=lang, index=0, start_line=1, end_line=5,
        checksum="hash", text="def f(): pass", metadata={"declaration": "def f():"},
    )


def register_repo(repo_repository, name, path):
    contract = RepositoryContract(
        id=name, name=name, path=str(path), branch="main", remote=None,
        registered_at="2026-01-01T00:00:00+00:00",
        last_sync="2026-01-01T00:00:00+00:00",
        status="healthy", enabled=True,
    )
    repo_repository.register(contract)


def setup_service(tmp_path):
    repo_dir      = tmp_path / "repositories"
    repo_repo     = RepositoryRepository(repo_dir)
    chunk_store   = ChunkStore(repo_dir / "chunks")
    knowledge_dir = repo_dir / "knowledge"
    registry      = build_default_registry()
    svc = CompilerService(repo_repo, chunk_store, registry, knowledge_dir, "default")
    return svc, repo_repo, chunk_store, knowledge_dir


class TestCompilerContracts:
    def test_evidence_contract_roundtrip(self):
        ev = EvidenceContract("repo", "a.py", "c1", 1, 5, "sum")
        assert EvidenceContract.from_dict(ev.to_dict()) == ev

    def test_entity_contract_roundtrip(self):
        ent = EntityContract("e1", "name", "Class", "repo", "a.py", "c1", "ev1", {})
        assert EntityContract.from_dict(ent.to_dict()) == ent

    def test_claim_contract_roundtrip(self):
        claim = ClaimContract("cl1", "subj", "pred", "obj", 0.9, "ev1", {})
        assert ClaimContract.from_dict(claim.to_dict()) == claim

    def test_relationship_contract_roundtrip(self):
        rel = RelationshipContract("r1", "src", "dst", "calls", "ev1", {})
        assert RelationshipContract.from_dict(rel.to_dict()) == rel


class TestCompilerStoreAndService:
    def test_build_repository(self, tmp_path):
        svc, repo_repo, chunk_store, knowledge_dir = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        chunk_store.save("backend", [make_chunk()])
        ents, claims, rels = svc.build_repository("backend")
        
        assert len(ents) >= 1
        assert len(claims) >= 1
        assert svc.exists("backend")
        
        # Verify load_knowledge returns identical objects
        loaded_ents, loaded_claims, loaded_rels = svc.load_knowledge("backend")
        assert len(loaded_ents) == len(ents)
        assert loaded_ents[0].id == ents[0].id

    def test_build_unregistered_raises(self, tmp_path):
        svc, _, _, _ = setup_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            svc.build_repository("ghost")

    def test_build_no_chunks_raises(self, tmp_path):
        svc, repo_repo, _, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        with pytest.raises(ChunkBuildError):
            svc.build_repository("backend")

    def test_build_workspace(self, tmp_path):
        svc, repo_repo, chunk_store, _ = setup_service(tmp_path)
        rp1 = tmp_path / "repo1"; rp1.mkdir()
        rp2 = tmp_path / "repo2"; rp2.mkdir()
        register_repo(repo_repo, "repo1", rp1)
        register_repo(repo_repo, "repo2", rp2)
        
        chunk_store.save("repo1", [make_chunk()])
        chunk_store.save("repo2", [make_chunk()])
        
        results = svc.build_workspace()
        assert "repo1" in results and "repo2" in results

    def test_refresh_repository(self, tmp_path):
        svc, repo_repo, chunk_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        chunk_store.save("backend", [make_chunk()])
        ents1, _, _ = svc.build_repository("backend")
        ents2, _, _ = svc.refresh_repository("backend")
        assert len(ents1) == len(ents2)

    def test_delete_knowledge(self, tmp_path):
        svc, repo_repo, chunk_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        chunk_store.save("backend", [make_chunk()])
        svc.build_repository("backend")
        assert svc.exists("backend")
        svc.delete("backend")
        assert not svc.exists("backend")

    def test_delete_nonexistent_ok(self, tmp_path):
        svc, _, _, _ = setup_service(tmp_path)
        svc.delete("ghost")  # should not raise

    def test_build_save_io_error(self, tmp_path):
        from unittest.mock import patch
        svc, repo_repo, chunk_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        chunk_store.save("backend", [make_chunk()])
        original_open = open
        def patched_open(path, *args, **kwargs):
            if Path(path).name == "backend.json" and len(args) > 0 and "w" in args[0]:
                raise IOError("disk write failed")
            return original_open(path, *args, **kwargs)
        with patch("builtins.open", patched_open):
            with pytest.raises(CompilerBuildError):
                svc.build_repository("backend")

    def test_build_workspace_ignores_errors(self, tmp_path):
        from unittest.mock import patch
        svc, repo_repo, chunk_store, _ = setup_service(tmp_path)
        rp1 = tmp_path / "repo1"; rp1.mkdir()
        rp2 = tmp_path / "repo2"; rp2.mkdir()
        register_repo(repo_repo, "repo1", rp1)
        register_repo(repo_repo, "repo2", rp2)
        chunk_store.save("repo1", [make_chunk()])
        chunk_store.save("repo2", [make_chunk()])
        
        original_build = svc.build_repository
        def patched_build(name):
            if name == "repo2":
                raise CompilerBuildError("failed")
            return original_build(name)
        with patch.object(svc, "build_repository", patched_build):
            results = svc.build_workspace()
        assert "repo1" in results
        assert "repo2" not in results

    def test_load_knowledge_not_found_raises(self, tmp_path):
        svc, _, _, _ = setup_service(tmp_path)
        with pytest.raises(CompilerBuildError, match="No compiled knowledge"):
            svc.load_knowledge("ghost")

    def test_load_knowledge_corrupted_json_raises(self, tmp_path):
        svc, _, _, knowledge_dir = setup_service(tmp_path)
        knowledge_dir.mkdir(parents=True, exist_ok=True)
        (knowledge_dir / "bad.json").write_text("bad json{", encoding="utf-8")
        with pytest.raises(CompilerBuildError, match="Corrupted"):
            svc.load_knowledge("bad")

    def test_load_knowledge_io_error_raises(self, tmp_path):
        from unittest.mock import patch
        svc, _, _, knowledge_dir = setup_service(tmp_path)
        knowledge_dir.mkdir(parents=True, exist_ok=True)
        (knowledge_dir / "r.json").write_text("{}", encoding="utf-8")
        with patch("builtins.open", side_effect=IOError("failed to read")):
            with pytest.raises(CompilerBuildError):
                svc.load_knowledge("r")

    def test_delete_knowledge_io_error_raises(self, tmp_path):
        from unittest.mock import patch
        svc, repo_repo, chunk_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        chunk_store.save("backend", [make_chunk()])
        svc.build_repository("backend")
        with patch("pathlib.Path.unlink", side_effect=OSError("unlink denied")):
            with pytest.raises(CompilerBuildError):
                svc.delete("backend")

    def test_compiler_skips_errors(self, tmp_path):
        from unittest.mock import patch
        from surfaces.cli.runtime.compiler.providers.source import SourceCompiler
        from surfaces.cli.core.errors import CompilerError
        svc, repo_repo, chunk_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        chunk_store.save("backend", [make_chunk()])
        
        def failing_compile(*args, **kwargs):
            raise CompilerError("failing compiler provider")
        with patch.object(SourceCompiler, "compile_chunk", failing_compile):
            ents, claims, rels = svc.build_repository("backend")
        # CompilerError should be caught inside KnowledgeCompiler.compile,
        # skipping the chunk and returning empty lists
        assert len(ents) == 0
        assert len(claims) == 0
        assert len(rels) == 0

