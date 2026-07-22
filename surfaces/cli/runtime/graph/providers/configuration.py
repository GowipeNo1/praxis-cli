"""ConfigurationGraphProvider — builds configuration and secrets linking edges."""
from typing import List, Tuple

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract
from surfaces.cli.runtime.index.contracts.index_contract import canonical_uri, EntityKind, RelationshipKind


class ConfigurationGraphProvider:
    provider_name: str = "configuration"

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

        for ent in entities:
            if ent.kind in ("Config", "Secret", "Environment"):
                kind = EntityKind.CONFIG
                if ent.kind == "Secret":
                    kind = EntityKind.SECRET
                elif ent.kind == "Environment":
                    kind = EntityKind.ENVIRONMENT

                uri = canonical_uri(repo_name, "entity", ent.id)
                nodes.append(NodeContract(
                    uri=uri,
                    kind=kind,
                    label=ent.name,
                    metadata=ent.metadata,
                    evidence_ids=[ent.evidence_id],
                ))

        for claim in claims:
            # Look for configuration-related claims (e.g. references, uses)
            if claim.predicate in ("references", "uses", "defines"):
                src_uri = canonical_uri(repo_name, "entity", claim.subject)
                dst_uri = canonical_uri(repo_name, "entity", claim.object)
                
                try:
                    rel = RelationshipKind[claim.predicate.upper()]
                except KeyError:
                    rel = RelationshipKind.USES

                edges.append(EdgeContract(
                    source_uri=src_uri,
                    target_uri=dst_uri,
                    relationship=rel,
                    evidence_id=claim.evidence,
                ))

        return nodes, edges
