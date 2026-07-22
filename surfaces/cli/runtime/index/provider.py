"""IndexProvider interface and structural registry protocol."""
from typing import Any, Dict, List, Protocol, runtime_checkable

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract


@runtime_checkable
class IndexProvider(Protocol):
    index_name: str

    def build(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> Dict[str, Any]:
        """Build the index for a repository and return its metadata summary."""
        ...

    def update(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> Dict[str, Any]:
        """Update an existing index."""
        ...

    def search(self, repo_name: str, query: str, **kwargs) -> List[Dict[str, Any]]:
        """Search the index for matching items."""
        ...

    def delete(self, repo_name: str) -> None:
        """Delete the persisted index files for a repository."""
        ...
