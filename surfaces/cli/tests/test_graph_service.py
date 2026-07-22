"""Tests for GraphService and CLI graph commands — Sprint 38."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from surfaces.cli.runtime.services.graph_service import GraphService
from surfaces.cli.runtime.services.compiler_service import CompilerService
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.errors import RepositoryNotFoundError, CompilerBuildError, GraphValidationError


def register_repo(repo_repository, name, path):
    contract = RepositoryContract(
        id=name, name=name, path=str(path), branch="main", remote=None,
        registered_at="2026-01-01T00:00:00+00:00",
        last_sync="2026-01-01T00:00:00+00:00",
        status="healthy", enabled=True,
    )
    repo_repository.register(contract)


def setup_service(tmp_path):
    repo_dir     = tmp_path / "repositories"
    repo_repo    = RepositoryRepository(repo_dir)
    
    # Mock CompilerService
    compiler_svc = MagicMock(spec=CompilerService)
    compiler_svc.exists.return_value = True
    compiler_svc._path.return_value = tmp_path / "knowledge_backend.json"
    compiler_svc.load_knowledge.return_value = ([], [], [])
    
    # Create knowledge file
    (tmp_path / "knowledge_backend.json").write_text("[]", encoding="utf-8")

    svc = GraphService(repo_repo, compiler_svc, repo_dir / "graph", "default")
    return svc, repo_repo, compiler_svc


class TestGraphService:
    def test_build_graph(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        graph, built = svc.build_graph("backend")
        assert built
        assert svc._graph_path("backend").exists()
        assert svc._manifest_path("backend").exists()

    def test_build_graph_incremental_skip(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        # Build 1
        _, built1 = svc.build_graph("backend")
        assert built1

        # Build 2 (incremental skip)
        _, built2 = svc.build_graph("backend")
        assert not built2

    def test_build_unregistered_raises(self, tmp_path):
        svc, _, _ = setup_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            svc.build_graph("ghost")

    def test_build_no_knowledge_raises(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        compiler_svc.exists.return_value = False
        with pytest.raises(CompilerBuildError):
            svc.build_graph("backend")

    def test_delete_graph(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_graph("backend")
        
        assert svc.exists("backend")
        svc.delete_graph("backend")
        assert not svc.exists("backend")

    def test_build_graph_read_knowledge_error(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        with patch("pathlib.Path.read_bytes", side_effect=IOError("read error")):
            with pytest.raises(GraphValidationError):
                svc.build_graph("backend")

    def test_build_graph_corrupt_manifest_skip(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_graph("backend")
        
        # Corrupt the manifest file
        manifest_file = svc._manifest_path("backend")
        manifest_file.write_text("corrupted content", encoding="utf-8")
        
        # Re-build should succeed
        graph, built = svc.build_graph("backend")
        assert built

    def test_build_graph_save_graph_error(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        original_open = open
        def patched_open(path, *args, **kwargs):
            if Path(path).name == "backend.json" and len(args) > 0 and "w" in args[0]:
                raise IOError("write failed")
            return original_open(path, *args, **kwargs)
            
        with patch("builtins.open", patched_open):
            with pytest.raises(GraphValidationError):
                svc.build_graph("backend")

    def test_build_graph_save_manifest_error(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        original_open = open
        def patched_open(path, *args, **kwargs):
            if Path(path).name == "backend_graph_manifest.json" and len(args) > 0 and "w" in args[0]:
                raise IOError("write failed")
            return original_open(path, *args, **kwargs)
            
        with patch("builtins.open", patched_open):
            with pytest.raises(GraphValidationError):
                svc.build_graph("backend")

    def test_build_graph_save_stats_error(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        original_open = open
        def patched_open(path, *args, **kwargs):
            if Path(path).name == "backend_graph_statistics.json" and len(args) > 0 and "w" in args[0]:
                raise IOError("write failed")
            return original_open(path, *args, **kwargs)
            
        with patch("builtins.open", patched_open):
            graph, built = svc.build_graph("backend")
            assert built  # write stats error is caught and skipped silently

    def test_build_workspace_ignores_errors(self, tmp_path):
        svc, repo_repo, compiler_svc = setup_service(tmp_path)
        rp1 = tmp_path / "repo1"; rp1.mkdir()
        rp2 = tmp_path / "repo2"; rp2.mkdir()
        register_repo(repo_repo, "repo1", rp1)
        register_repo(repo_repo, "repo2", rp2)
        
        original_build = svc.build_graph
        def patched_build(name, *args, **kwargs):
            if name == "repo2":
                raise GraphValidationError("forced failure")
            return original_build(name, *args, **kwargs)
            
        with patch.object(svc, "build_graph", patched_build):
            results = svc.build_workspace()
        assert "repo1" in results
        assert "repo2" not in results

    def test_load_graph_missing_raises(self, tmp_path):
        svc, _, _ = setup_service(tmp_path)
        with pytest.raises(GraphValidationError):
            svc.load_graph("ghost")

    def test_load_graph_corrupt_json(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_graph("backend")
        
        # Write corrupted JSON
        svc._graph_path("backend").write_text("not json", encoding="utf-8")
        with pytest.raises(GraphValidationError):
            svc.load_graph("backend")

    def test_load_graph_io_error(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_graph("backend")
        
        with patch("builtins.open", side_effect=IOError("read error")):
            with pytest.raises(GraphValidationError):
                svc.load_graph("backend")

    def test_refresh_graph(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        svc.build_graph("backend")
        graph = svc.refresh_graph("backend")
        assert len(graph.nodes) >= 2

    def test_delete_graph_io_error(self, tmp_path):
        svc, repo_repo, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        svc.build_graph("backend")
        
        with patch("pathlib.Path.unlink", side_effect=OSError("unlink failed")):
            svc.delete_graph("backend")  # should not raise

