"""VectorRetrievalProvider — queries vector index."""
from typing import List

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult
from surfaces.cli.runtime.services.index_service import IndexService


class VectorRetrievalProvider:
    provider_name: str = "vector"

    def __init__(self, index_service: IndexService) -> None:
        self._index_service = index_service

    def search(self, repo_name: str, query: QueryContract) -> List[RetrievalResult]:
        try:
            prov = self._index_service._manager.get("vector")
            raw_res = prov.search(repo_name, query.query)
        except Exception:
            return []

        results = []
        for item in raw_res:
            results.append(RetrievalResult(
                uri=item["id"],  # Vector stubs store ID as URI
                score=item["score"],
                evidence="Semantic Match",
                source="vector",
                metadata={},
            ))
        return results
