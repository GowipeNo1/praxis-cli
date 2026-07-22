"""Tests for IndexService and CLI index commands — Sprint 37."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from surfaces.cli.runtime.index.manager import IndexManager
from surfaces.cli.runtime.index.providers.vector import VectorProvider
from surfaces.cli.runtime.index.providers.keyword import KeywordProvider
from surfaces.cli.runtime.index.providers.symbol import SymbolProvider
from surfaces.cli.runtime.index.providers.metadata import MetadataProvider
from surfaces.cli.runtime.services.index_service import IndexService
from surfaces.cli.runtime.services.compiler_service import CompilerService
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.errors import (
    RepositoryNotFoundError, CompilerBuildError, IndexBuildError, ManifestError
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
    
    # Mock CompilerService
    compiler_svc = MagicMock(spec=CompilerService)
    compiler_svc.exists.return_value = True
    compiler_svc._path.return_value = tmp_path / "knowledge_backend.json"
    compiler_svc.load_knowledge.return_value = ([], [], [])
    
    # Create knowledge file
    (tmp_path / "knowledge_backend.json").write_text("[]", encoding="utf-8")

    mgr = IndexManager()
    mgr.register(VectorProvider(repo_dir / "indexes" / "vector"))
    mgr.register(KeywordProvider(repo_dir / "indexes" / "keyword"))
    mgr.register(SymbolProvider(repo_dir / "indexes" / "symbol"))
    mgr.register(MetadataProvider(repo_dir / "indexes" / "metadata"))

    svc = IndexService(
        repo_repo, compiler_svc, mgr, repo_dir / "indexes", "default"
    )
    return svc, repo_repo, compiler_svc


class TestIndexService:
    def test_build_index(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        summaries, built = svc.build_index("backend")
        assert built
        assert "vector" in summaries
        assert svc._manifest_path("backend").exists()

    def test_build_index_incremental_skip(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        # Build 1
        _, built1 = svc.build_index("backend")
        assert built1

        # Build 2 (incremental skip)
        _, built2 = svc.build_index("backend")
        assert not built2

        # Build 3 (force rebuild)
        _, built3 = svc.build_index("backend", force=True)
        assert built3

    def test_build_unregistered_raises(self, tmp_path):
        svc, _, _ = setup_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            svc.build_index("ghost")

    def test_build_no_knowledge_raises(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        compiler_svc.exists.return_value = False
        with pytest.raises(CompilerBuildError):
            svc.build_index("backend")

    def test_delete_index(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_index("backend")
        
        assert svc._manifest_path("backend").exists()
        svc.delete_index("backend")
        assert not svc._manifest_path("backend").exists()

    def test_get_manifest_missing_raises(self, tmp_path):
        svc, _, _ = setup_service(tmp_path)
        with pytest.raises(ManifestError):
            svc.get_manifest("ghost")

    def test_get_index_status(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        statuses = svc.get_index_status()
        assert not statuses[0]["indexed"]
        
        svc.build_index("backend")
        statuses = svc.get_index_status()
        assert statuses[0]["indexed"]

    def test_get_manifest_io_error(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_index("backend")
        with patch("builtins.open", side_effect=IOError("read failed")):
            with pytest.raises(ManifestError):
                svc.get_manifest("backend")

    def test_build_index_read_knowledge_error(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        with patch("pathlib.Path.read_bytes", side_effect=IOError("read error")):
            with pytest.raises(IndexBuildError):
                svc.build_index("backend")

    def test_build_index_corrupt_manifest_skip(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_index("backend")
        
        # Corrupt the manifest file
        manifest_file = svc._manifest_path("backend")
        manifest_file.write_text("corrupted content", encoding="utf-8")
        
        # Re-build should succeed (by forcing rebuild due to corrupt manifest)
        summary, built = svc.build_index("backend")
        assert built

    def test_build_index_write_manifest_error(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        original_open = open
        def patched_open(path, *args, **kwargs):
            if Path(path).name == "backend_manifest.json" and len(args) > 0 and "w" in args[0]:
                raise IOError("write failed")
            return original_open(path, *args, **kwargs)
            
        with patch("builtins.open", patched_open):
            with pytest.raises(IndexBuildError):
                svc.build_index("backend")

    def test_build_index_write_report_error(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        original_open = open
        def patched_open(path, *args, **kwargs):
            if Path(path).name == "backend_compile_report.json" and len(args) > 0 and "w" in args[0]:
                raise IOError("write failed")
            return original_open(path, *args, **kwargs)
            
        with patch("builtins.open", patched_open):
            summary, built = svc.build_index("backend")
            assert built  # write report error is caught and skipped silently

    def test_build_workspace_ignores_errors(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp1 = tmp_path / "repo1"; rp1.mkdir()
        rp2 = tmp_path / "repo2"; rp2.mkdir()
        register_repo(repo_repo, "repo1", rp1)
        register_repo(repo_repo, "repo2", rp2)
        
        original_build = svc.build_index
        def patched_build(name, *args, **kwargs):
            if name == "repo2":
                raise IndexBuildError("forced failure")
            return original_build(name, *args, **kwargs)
            
        with patch.object(svc, "build_index", patched_build):
            results = svc.build_workspace()
        assert "repo1" in results
        assert "repo2" not in results

    def test_refresh_index(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        svc.build_index("backend")
        summary = svc.refresh_index("backend")
        assert "vector" in summary

    def test_get_index_status_corrupt_manifest_graceful(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_index("backend")
        
        # Corrupt the manifest
        svc._manifest_path("backend").write_text("corrupted content", encoding="utf-8")
        statuses = svc.get_index_status()
        assert statuses[0]["indexed"]
        # should not contain compiled_at since get_manifest fails
        assert "compiled_at" not in statuses[0]

