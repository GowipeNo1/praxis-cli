"""GraphRegistry — registers and manages GraphProvider implementations."""
from typing import Dict, List

from surfaces.cli.runtime.graph.provider import GraphProvider


class GraphRegistry:
    def __init__(self) -> None:
        self._providers: Dict[str, GraphProvider] = {}

    def register(self, provider: GraphProvider) -> None:
        self._providers[provider.provider_name] = provider

    def list(self) -> List[str]:
        return sorted(self._providers.keys())

    def providers(self) -> List[GraphProvider]:
        return [self._providers[k] for k in self.list()]


def build_default_registry() -> GraphRegistry:
    from surfaces.cli.runtime.graph.providers.repository import RepositoryGraphProvider
    from surfaces.cli.runtime.graph.providers.symbol import SymbolGraphProvider
    from surfaces.cli.runtime.graph.providers.dependency import DependencyGraphProvider
    from surfaces.cli.runtime.graph.providers.configuration import ConfigurationGraphProvider

    reg = GraphRegistry()
    reg.register(RepositoryGraphProvider())
    reg.register(SymbolGraphProvider())
    reg.register(DependencyGraphProvider())
    reg.register(ConfigurationGraphProvider())
    return reg
