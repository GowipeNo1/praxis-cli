"""
KnowledgeRuntime — Unified Serving API (The OS API).
Consolidates search queries, graph topology searches, and compiler statistics.
"""
from typing import Any, Dict

from surfaces.cli.runtime.services.index_service import IndexService
from surfaces.cli.runtime.services.graph_service import GraphService
from surfaces.cli.runtime.services.index_service import ManifestContract
from surfaces.cli.runtime.graph.contracts.graph_contract import GraphContract
from surfaces.cli.runtime.services.retrieval_service import RetrievalService
from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.context_contract import ContextContract


class KnowledgeRuntime:
    def __init__(
        self,
        retrieval_service: RetrievalService,
        index_service: IndexService,
        graph_service: GraphService,
    ) -> None:
        self._retrieval_service = retrieval_service
        self._index_service = index_service
        self._graph_service = graph_service
        self._last_diagnostics: Dict[str, Any] = {}

    def retrieve(self, repo_name: str, query: QueryContract) -> ContextContract:
        context = self._retrieval_service.execute_retrieval(repo_name, query)
        self._last_diagnostics = context.diagnostics
        return context

    def graph(self, repo_name: str) -> GraphContract:
        return self._graph_service.load_graph(repo_name)

    def indexes(self, repo_name: str) -> ManifestContract:
        return self._index_service.get_manifest(repo_name)

    def statistics(self, repo_name: str) -> Dict[str, Any]:
        """Aggregate compiled graph and manifest index stats."""
        stats = {}
        try:
            m = self.indexes(repo_name)
            stats["index"] = m.statistics
        except Exception:
            stats["index"] = {}

        try:
            g = self.graph(repo_name)
            stats["graph"] = g.statistics
        except Exception:
            stats["graph"] = {}

        return stats

    def diagnostics(self) -> Dict[str, Any]:
        return self._last_diagnostics
