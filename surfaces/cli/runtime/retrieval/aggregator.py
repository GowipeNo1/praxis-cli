"""Aggregator — merges retrieval results, deduplicates URIs, and collects raw scores."""
from typing import Dict, List

from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult
from surfaces.cli.runtime.retrieval.contracts.score_contract import ScoreContract


class Aggregator:
    def aggregate(
        self,
        provider_results: Dict[str, List[RetrievalResult]],
    ) -> List[ScoreContract]:
        """Group and map raw scores for all matched URIs across providers."""
        uri_map: Dict[str, Dict[str, float]] = {}

        for prov_name, results in provider_results.items():
            for r in results:
                if r.uri not in uri_map:
                    uri_map[r.uri] = {
                        "keyword": 0.0,
                        "vector": 0.0,
                        "graph": 0.0,
                        "symbol": 0.0,
                        "metadata": 0.0,
                    }
                # Keep maximum score from that provider if URI is matched multiple times
                uri_map[r.uri][prov_name] = max(uri_map[r.uri][prov_name], r.score)

        contracts = []
        for uri, scores in uri_map.items():
            contracts.append(ScoreContract(
                uri=uri,
                keyword_score=scores["keyword"],
                vector_score=scores["vector"],
                graph_score=scores["graph"],
                symbol_score=scores["symbol"],
                metadata_score=scores["metadata"],
                final_score=0.0,
            ))
        return contracts
