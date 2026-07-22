"""Tests for Serving Runtime, RetrievalService, and CLI commands — Sprint 39."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.services.retrieval_service import RetrievalService
from surfaces.cli.runtime.services.index_service import IndexService
from surfaces.cli.runtime.services.graph_service import GraphService
from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.errors import RetrievalError


def register_repo(repo_repository, name, path):
    contract = RepositoryContract(
        id=name, name=name, path=str(path), branch="main", remote=None,
        registered_at="2026-01-01T00:00:00+00:00",
        last_sync="2026-01-01T00:00:00+00:00",
        status="healthy", enabled=True,
    )
    repo_repository.register(contract)


def setup_service(tmp_path):
    repo_dir    = tmp_path / "repositories"
    repo_repo   = RepositoryRepository(repo_dir)
    
    index_svc = MagicMock(spec=IndexService)
    index_svc._manager = MagicMock()
    index_svc._manager.get.return_value.search.return_value = [{"id": "uri1", "score": 0.9, "uri": "uri1"}]
    
    graph_svc = MagicMock(spec=GraphService)
    graph_svc.exists.return_value = True

    svc = RetrievalService(index_svc, graph_svc, repo_dir / "retrieval", "default")
    runtime = KnowledgeRuntime(svc, index_svc, graph_svc)
    return runtime, repo_repo


class TestKnowledgeRuntime:
    def test_hybrid_retrieval(self, tmp_path):
        runtime, repo_repo = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        q = QueryContract("database migration", search_modes=["keyword", "vector"])
        context = runtime.retrieve("backend", q)
        
        assert len(context.results) >= 1
        assert context.diagnostics["total_time_ms"] >= 0

    def test_statistics_and_diagnostics(self, tmp_path):
        runtime, repo_repo = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        q = QueryContract("auth", search_modes=["keyword"])
        runtime.retrieve("backend", q)
        
        assert "providers_used" in runtime.diagnostics()
        stats = runtime.statistics("backend")
        assert "index" in stats
        assert "graph" in stats

    def test_retrieval_provider_search_error(self, tmp_path):
        runtime, repo_repo = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        # force search exception
        mock_prov = MagicMock()
        mock_prov.search.side_effect = ValueError("search error")
        runtime._retrieval_service._registry.get = MagicMock(return_value=mock_prov)
        q = QueryContract("auth", search_modes=["keyword"])
        context = runtime.retrieve("backend", q)
        # Should gracefully finish with empty results
        assert context.results == []

    def test_retrieval_persistence_write_error(self, tmp_path):
        from unittest.mock import patch
        runtime, repo_repo = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        q = QueryContract("auth", search_modes=["keyword"])
        with patch("builtins.open", side_effect=IOError("write error")):
            context = runtime.retrieve("backend", q)
            # Retrieval finishes successfully despite cache write failure
            assert context.diagnostics["total_time_ms"] >= 0

    def test_runtime_statistics_errors(self, tmp_path):
        runtime, repo_repo = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)

        # Force exceptions on indexes() and graph()
        runtime.indexes = MagicMock(side_effect=ValueError("index error"))
        runtime.graph = MagicMock(side_effect=ValueError("graph error"))
        
        stats = runtime.statistics("backend")
        assert stats["index"] == {}
        assert stats["graph"] == {}


