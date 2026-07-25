"""RetrievalRegistry — manages retrieval providers."""
from typing import Any, Dict, List

from surfaces.cli.runtime.retrieval.provider import RetrievalProvider


class RetrievalRegistry:
    def __init__(self) -> None:
        self._providers: Dict[str, RetrievalProvider] = {}

    def register(self, provider: RetrievalProvider) -> None:
        self._providers[provider.provider_name] = provider

    def get(self, name: str) -> RetrievalProvider:
        return self._providers[name]

    def list(self) -> List[str]:
        return sorted(self._providers.keys())


def build_default_registry(index_service: Any, graph_service: Any) -> RetrievalRegistry:
    from surfaces.cli.runtime.retrieval.providers.keyword import KeywordRetrievalProvider
    from surfaces.cli.runtime.retrieval.providers.vector import VectorRetrievalProvider
    from surfaces.cli.runtime.retrieval.providers.symbol import SymbolRetrievalProvider
    from surfaces.cli.runtime.retrieval.providers.graph import GraphRetrievalProvider
    from surfaces.cli.runtime.retrieval.providers.metadata import MetadataRetrievalProvider

    reg = RetrievalRegistry()
    reg.register(KeywordRetrievalProvider(index_service))
    reg.register(VectorRetrievalProvider(index_service))
    reg.register(SymbolRetrievalProvider(index_service))
    reg.register(GraphRetrievalProvider(graph_service))
    reg.register(MetadataRetrievalProvider(index_service))
    return reg
