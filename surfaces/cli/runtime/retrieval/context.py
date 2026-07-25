"""ContextBuilder — assembles final evidence-backed retrieval contexts."""
import time
from typing import Any, Dict, List, Tuple

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.score_contract import ScoreContract
from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult
from surfaces.cli.runtime.retrieval.contracts.context_contract import ContextContract


class ContextBuilder:
    def build(
        self,
        query: QueryContract,
        ranked_scores: List[ScoreContract],
        provider_results: Dict[str, List[RetrievalResult]],
        diagnostics: Dict[str, Any],
    ) -> ContextContract:
        # Resolve best evidence for each matched URI
        uri_evidence: Dict[str, Tuple[Any, str, Dict[str, Any]]] = {}
        for prov_name, results in provider_results.items():
            for r in results:
                # Keep evidence from the provider with the highest score
                if r.uri not in uri_evidence or r.score > uri_evidence[r.uri][3]:
                    uri_evidence[r.uri] = (r.evidence, r.source, r.metadata, r.score)

        final_results = []
        for score_contract in ranked_scores[:query.max_results]:
            evidence, source, metadata, _ = uri_evidence[score_contract.uri]
            final_results.append(RetrievalResult(
                uri=score_contract.uri,
                score=round(score_contract.final_score, 4),
                evidence=evidence,
                source=source,
                metadata=metadata,
            ))

        statistics = {
            "top_score": final_results[0].score if final_results else 0.0,
            "total_matches": len(ranked_scores),
            "served_results": len(final_results),
        }

        return ContextContract(
            query=query.query,
            results=final_results,
            statistics=statistics,
            diagnostics=diagnostics,
        )
