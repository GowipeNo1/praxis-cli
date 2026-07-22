"""SymbolRetrievalProvider — queries symbol navigation index."""
from typing import List

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult
from surfaces.cli.runtime.services.index_service import IndexService
from surfaces.cli.runtime.index.contracts.index_contract import canonical_uri


class SymbolRetrievalProvider:
    provider_name: str = "symbol"

    def __init__(self, index_service: IndexService) -> None:
        self._index_service = index_service

    def search(self, repo_name: str, query: QueryContract) -> List[RetrievalResult]:
        try:
            prov = self._index_service._manager.get("symbol")
            raw_res = prov.search(repo_name, query.query)
        except Exception:
            return []

        results = []
        for item in raw_res:
            uri = canonical_uri(repo_name, "entity", item["id"])
            results.append(RetrievalResult(
                uri=uri,
                score=1.0,
                evidence=f"Symbol navigation: {item['name']}",
                source="symbol",
                metadata=item,
            ))
        return results
