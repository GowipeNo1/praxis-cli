"""Tests for QueryContract, Scorer, Planner, Aggregator, and Ranker — Sprint 39."""
import pytest

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult
from surfaces.cli.runtime.retrieval.contracts.score_contract import ScoreContract
from surfaces.cli.runtime.retrieval.contracts.context_contract import ContextContract
from surfaces.cli.runtime.retrieval.planner import RetrievalPlanner
from surfaces.cli.runtime.retrieval.aggregator import Aggregator
from surfaces.cli.runtime.retrieval.ranker import Ranker
from surfaces.cli.runtime.retrieval.context import ContextBuilder
from surfaces.cli.core.errors import PlannerError, RankingError


class TestRetrievalContracts:
    def test_query_contract(self):
        q = QueryContract("where is auth", max_results=5, search_modes=["keyword"])
        assert q.query == "where is auth"
        assert q.search_modes == ["keyword"]

    def test_result_roundtrip(self):
        r = RetrievalResult("uri1", 0.9, "evidence", "source", {"k": 1})
        assert r.to_dict()["score"] == 0.9

    def test_context_roundtrip(self):
        r = RetrievalResult("uri1", 0.9, "evidence", "source", {})
        c = ContextContract("query", [r], {"stats": 1}, {"diag": 2})
        assert len(c.to_dict()["results"]) == 1

    def test_score_contract(self):
        s = ScoreContract("uri1", 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        assert s.to_dict()["keyword_score"] == 1.0


class TestPlanner:
    def test_plan_heuristics(self):
        planner = RetrievalPlanner()
        
        # Test symbol detection
        modes_symbol = planner.plan(QueryContract("where is the class AuthManager implemented"))
        assert "symbol" in modes_symbol
        assert "graph" in modes_symbol

        # Test config detection
        modes_config = planner.plan(QueryContract("database migration configuration password"))
        assert "vector" in modes_config
        assert "metadata" in modes_config

        # Test empty query
        with pytest.raises(PlannerError):
            planner.plan(QueryContract(""))

    def test_plan_fallback(self):
        planner = RetrievalPlanner()
        modes = planner.plan(QueryContract("generic search query"))
        assert "keyword" in modes
        assert "vector" in modes
        assert "symbol" in modes


    def test_plan_explicit_modes(self):
        planner = RetrievalPlanner()
        modes = planner.plan(QueryContract("query", search_modes=["keyword"]))
        assert modes == ["keyword"]


class TestAggregator:
    def test_aggregate_merges_scores(self):
        agg = Aggregator()
        r1 = RetrievalResult("uri1", 0.8, "ev1", "keyword", {})
        r2 = RetrievalResult("uri1", 0.9, "ev2", "vector", {})
        
        provider_res = {
            "keyword": [r1],
            "vector": [r2]
        }
        scores = agg.aggregate(provider_res)
        assert len(scores) == 1
        assert scores[0].keyword_score == 0.8
        assert scores[0].vector_score == 0.9


class TestRanker:
    def test_ranker_sorting(self):
        ranker = Ranker()
        s1 = ScoreContract("uri1", 1.0, 0.0, 0.0, 0.0, 0.0, 0.0) # Keyword score 1.0 * weight 0.3 = 0.3
        s2 = ScoreContract("uri2", 0.0, 1.0, 0.0, 0.0, 0.0, 0.0) # Vector score 1.0 * weight 0.3 = 0.3
        
        ranked = ranker.rank([s1, s2])
        assert len(ranked) == 2
        # uri1 should sort before uri2 because they have identical scores and uri1 is alphabetically lower
        assert ranked[0].uri == "uri1"

    def test_invalid_weights_raises(self):
        with pytest.raises(RankingError):
            Ranker({"keyword": 0.5}) # weights sum is 0.5, which is invalid


class TestRetrievalProviders:
    def test_keyword_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.retrieval.providers.keyword import KeywordRetrievalProvider
        idx_svc = MagicMock()
        mock_prov = MagicMock()
        mock_prov.search.return_value = [{"uri": "praxis://workspace/backend/entity/1"}]
        idx_svc._manager.get.return_value = mock_prov

        p = KeywordRetrievalProvider(idx_svc)
        res = p.search("backend", QueryContract("test"))
        assert len(res) == 1
        assert res[0].uri == "praxis://workspace/backend/entity/1"

    def test_vector_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.retrieval.providers.vector import VectorRetrievalProvider
        idx_svc = MagicMock()
        mock_prov = MagicMock()
        mock_prov.search.return_value = [{"id": "praxis://workspace/backend/entity/1", "score": 0.9}]
        idx_svc._manager.get.return_value = mock_prov

        p = VectorRetrievalProvider(idx_svc)
        res = p.search("backend", QueryContract("test"))
        assert len(res) == 1
        assert res[0].uri == "praxis://workspace/backend/entity/1"

    def test_symbol_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.retrieval.providers.symbol import SymbolRetrievalProvider
        idx_svc = MagicMock()
        mock_prov = MagicMock()
        mock_prov.search.return_value = [{"id": "1", "name": "Foo"}]
        idx_svc._manager.get.return_value = mock_prov

        p = SymbolRetrievalProvider(idx_svc)
        res = p.search("backend", QueryContract("test"))
        assert len(res) == 1
        assert "1" in res[0].uri

    def test_metadata_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.retrieval.providers.metadata import MetadataRetrievalProvider
        idx_svc = MagicMock()
        mock_prov = MagicMock()
        mock_prov.search.return_value = [{"indexed_providers": ["keyword"]}]
        idx_svc._manager.get.return_value = mock_prov

        p = MetadataRetrievalProvider(idx_svc)
        res = p.search("backend", QueryContract("test"))
        assert len(res) == 1
        assert res[0].metadata["indexed_providers"] == ["keyword"]

    def test_graph_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.retrieval.providers.graph import GraphRetrievalProvider
        from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
        from surfaces.cli.runtime.index.contracts.index_contract import EntityKind
        graph_svc = MagicMock()
        graph = MagicMock()
        
        node = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "Auth", {}, ["ev1"])
        graph.nodes = {"praxis://workspace/backend/entity/1": node}
        graph.children.return_value = ["praxis://workspace/backend/entity/child"]
        graph.parents.return_value = ["praxis://workspace/backend/entity/parent"]
        graph_svc.load_graph.return_value = graph
        graph_svc.exists.return_value = True

        p = GraphRetrievalProvider(graph_svc)
        res = p.search("backend", QueryContract("Auth"))
        assert len(res) >= 1

    def test_provider_errors(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.retrieval.providers.keyword import KeywordRetrievalProvider
        from surfaces.cli.runtime.retrieval.providers.graph import GraphRetrievalProvider
        
        # 1. Keyword search throws
        idx_svc = MagicMock()
        idx_svc._manager.get.side_effect = ValueError("missing")
        p_key = KeywordRetrievalProvider(idx_svc)
        assert p_key.search("backend", QueryContract("test")) == []

        # 2. Graph load throws
        graph_svc = MagicMock()
        graph_svc.exists.return_value = True
        graph_svc.load_graph.side_effect = ValueError("corrupt")
        p_graph = GraphRetrievalProvider(graph_svc)
        assert p_graph.search("backend", QueryContract("test")) == []

        # 3. Graph does not exist
        graph_svc.exists.return_value = False
        assert p_graph.search("backend", QueryContract("test")) == []

    def test_registry_missing(self):
        from surfaces.cli.runtime.retrieval.registry import RetrievalRegistry
        reg = RetrievalRegistry()
        with pytest.raises(KeyError):
            reg.get("ghost")


