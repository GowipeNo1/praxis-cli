"""DependencyGraphProvider — builds code references, imports, and calls edges."""
from typing import List, Tuple

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract
from surfaces.cli.runtime.index.contracts.index_contract import canonical_uri, EntityKind, RelationshipKind


class DependencyGraphProvider:
    provider_name: str = "dependency"

    def build(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> Tuple[List[NodeContract], List[EdgeContract]]:
        nodes = []
        edges = []

        # Dependency relationships (calls, imports, inherits, implements, etc.)
        for rel in relationships:
            # Resolve URIs. If they are entities/documents, build URIs
            source_uri = rel.source
            if not source_uri.startswith("praxis://"):
                source_uri = canonical_uri(repo_name, "entity", rel.source)

            target_uri = rel.target
            if not target_uri.startswith("praxis://"):
                target_uri = canonical_uri(repo_name, "entity", rel.target)

            try:
                rel_kind = RelationshipKind[rel.type.upper()]
            except KeyError:
                rel_kind = RelationshipKind.USES

            edges.append(EdgeContract(
                source_uri=source_uri,
                target_uri=target_uri,
                relationship=rel_kind,
                evidence_id=rel.evidence_id,
            ))

        return nodes, edges
