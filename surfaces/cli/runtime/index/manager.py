"""IndexManager — orchestrates registration, execution, and removal of index providers."""
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.index.provider import IndexProvider
from surfaces.cli.core.errors import ProviderNotFoundError


class IndexManager:
    def __init__(self) -> None:
        self._providers: Dict[str, IndexProvider] = {}

    def register(self, provider: IndexProvider) -> None:
        self._providers[provider.index_name] = provider

    def get(self, index_name: str) -> IndexProvider:
        if index_name not in self._providers:
            raise ProviderNotFoundError(f"Index provider \'{index_name}\' not registered.")
        return self._providers[index_name]

    def build_all(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> Dict[str, Any]:
        """Pass the knowledge IR elements to each registered provider."""
        results = {}
        for name, provider in self._providers.items():
            results[name] = provider.build(repo_name, workspace, entities, claims, relationships)
        return results

    def delete_all(self, repo_name: str) -> None:
        for provider in self._providers.values():
            provider.delete(repo_name)

    def providers(self) -> List[str]:
        return sorted(self._providers.keys())
