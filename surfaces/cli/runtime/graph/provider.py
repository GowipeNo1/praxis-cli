"""GraphProvider interface protocol."""
from typing import List, Protocol, Tuple, runtime_checkable

from praxis.contracts.entity_contract import EntityContract
from praxis.contracts.claim_contract import ClaimContract
from praxis.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract


@runtime_checkable
class GraphProvider(Protocol):
    provider_name: str

    def build(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> Tuple[List[NodeContract], List[EdgeContract]]:
        """Compile Knowledge IR elements into nodes and edges."""
        ...
