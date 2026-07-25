"""RetrievalService — handles multi-provider query planning, aggregation, ranking, caching, and diagnostics."""
from surfaces.cli.core.paths import flatten_repo_slug
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.context_contract import ContextContract
from surfaces.cli.runtime.retrieval.planner import RetrievalPlanner
from surfaces.cli.runtime.retrieval.registry import build_default_registry
from surfaces.cli.runtime.retrieval.aggregator import Aggregator
from surfaces.cli.runtime.retrieval.ranker import Ranker
from surfaces.cli.runtime.retrieval.context import ContextBuilder
from surfaces.cli.services.workspace_service import WorkspaceService
from surfaces.cli.core.errors import RetrievalError


class RetrievalService:
    def __init__(
        self,
        index_service: Any,
        graph_service: Any,
        retrieval_dir: Path,
        workspace_name: str,
    ) -> None:
        self._retrieval_dir = retrieval_dir
        self._workspace = workspace_name
        self._registry = build_default_registry(index_service, graph_service)
        self._planner = RetrievalPlanner()
        self._aggregator = Aggregator()
        self._ranker = Ranker()
        self._context_builder = ContextBuilder()

        self._cache_dir = retrieval_dir / "cache"
        self._history_dir = retrieval_dir / "query_history"
        self._diagnostics_dir = retrieval_dir / "diagnostics"

    def execute_retrieval(self, repo_name: str, query: QueryContract) -> ContextContract:
        """Serve hybrid context from planned search providers."""
        t_start = time.perf_counter()
        
        # 1. Query planning
        active_providers = self._planner.plan(query)
        t_plan = int((time.perf_counter() - t_start) * 1000)

        # 2. Execution
        provider_results = {}
        duplicates_removed = 0
        
        t_search_start = time.perf_counter()
        for name in active_providers:
            try:
                provider = self._registry.get(name)
                provider_results[name] = provider.search(repo_name, query)
            except Exception:
                provider_results[name] = []
        t_search = int((time.perf_counter() - t_search_start) * 1000)

        # 3. Aggregation & Ranking
        t_rank_start = time.perf_counter()
        scores = self._aggregator.aggregate(provider_results)
        ranked = self._ranker.rank(scores)
        t_rank = int((time.perf_counter() - t_rank_start) * 1000)

        t_total = int((time.perf_counter() - t_start) * 1000)

        # Diagnostics
        diagnostics = {
            "providers_used": len(active_providers),
            "results_found": len(ranked),
            "duplicates_removed": duplicates_removed,
            "retrieval_time_ms": t_search + t_plan,
            "ranking_time_ms": t_rank,
            "total_time_ms": t_total,
        }

        # Build Context
        context = self._context_builder.build(query, ranked, provider_results, diagnostics)

        # Persist cache & diagnostics
        self._persist_query_data(repo_name, query.query, context, diagnostics)

        return context

    def _persist_query_data(self, repo_name: str, query_str: str, context: ContextContract, diag: dict) -> None:
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._history_dir.mkdir(parents=True, exist_ok=True)
        self._diagnostics_dir.mkdir(parents=True, exist_ok=True)

        query_hash = str(hash(query_str))
        try:
            # Query cache
            with open(self._cache_dir / f"{flatten_repo_slug(repo_name)}_{query_hash}.json", "w", encoding="utf-8") as fh:
                json.dump(context.to_dict(), fh, indent=2)
            
            # Query diagnostics
            with open(self._diagnostics_dir / f"{flatten_repo_slug(repo_name)}_{query_hash}.json", "w", encoding="utf-8") as fh:
                json.dump(diag, fh, indent=2)
        except Exception:
            pass
