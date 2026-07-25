"""Ranker — computes weighted retrieval scores and sorts results stably."""
from typing import Dict, List

from surfaces.cli.runtime.retrieval.contracts.score_contract import ScoreContract
from surfaces.cli.core.errors import RankingError


class Ranker:
    def __init__(self, weights: Dict[str, float] = None) -> None:
        # Configured defaults, not learned or tuned against a labelled set — a final_score
        # is a weighted blend of provider hits, not a measured relevance. The vector leg
        # is a local stub (see runtime/retrieval/providers/vector.py).
        self.weights = weights or {
            "keyword": 0.30,
            "vector": 0.30,
            "graph": 0.20,
            "symbol": 0.15,
            "metadata": 0.05,
        }
        # Validate weights sum to ~1.0
        if not (0.99 <= sum(self.weights.values()) <= 1.01):
            raise RankingError("Retrieval ranking weights must sum to 1.0")

    def rank(self, scores: List[ScoreContract]) -> List[ScoreContract]:
        for s in scores:
            s.final_score = (
                s.keyword_score * self.weights["keyword"] +
                s.vector_score * self.weights["vector"] +
                s.graph_score * self.weights["graph"] +
                s.symbol_score * self.weights["symbol"] +
                s.metadata_score * self.weights["metadata"]
            )
        # Sort descending by final score, using URI as stable secondary sort key
        return sorted(scores, key=lambda s: (-s.final_score, s.uri))
