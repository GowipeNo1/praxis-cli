"""RetrievalProvider protocol."""
from typing import List, Protocol, runtime_checkable

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult


@runtime_checkable
class RetrievalProvider(Protocol):
    provider_name: str

    def search(
        self,
        repo_name: str,
        query: QueryContract,
    ) -> List[RetrievalResult]:
        """Execute search on the underlying index/graph and return results."""
        ...
