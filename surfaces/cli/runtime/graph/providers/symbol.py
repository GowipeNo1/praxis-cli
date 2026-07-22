"""SymbolGraphProvider — builds Symbol containment structures."""
from typing import List, Tuple

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract
from surfaces.cli.runtime.index.contracts.index_contract import canonical_uri, EntityKind, RelationshipKind


class SymbolGraphProvider:
    provider_name: str = "symbol"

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
            # Map Class/Function kinds
            if ent.kind in ("Class", "Function", "Method"):
                kind = EntityKind.CLASS if ent.kind == "Class" else EntityKind.FUNCTION
                uri = canonical_uri(repo_name, "entity", ent.id)
                nodes.append(NodeContract(
                    uri=uri,
                    kind=kind,
                    label=ent.name,
                    metadata=ent.metadata,
                    evidence_ids=[ent.evidence_id],
                ))

                # Edge: Document contains Symbol
                doc_uri = canonical_uri(repo_name, "document", ent.document)
                edges.append(EdgeContract(
                    source_uri=doc_uri,
                    target_uri=uri,
                    relationship=RelationshipKind.CONTAINS,
                    evidence_id=ent.evidence_id,
                ))

        return nodes, edges
