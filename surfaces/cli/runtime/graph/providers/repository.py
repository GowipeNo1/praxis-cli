"""RepositoryGraphProvider — builds repository structural node/edge trees."""
from typing import List, Tuple

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract
from surfaces.cli.runtime.index.contracts.index_contract import canonical_uri, EntityKind, RelationshipKind


class RepositoryGraphProvider:
    provider_name: str = "repository"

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

        # Create Workspace Root node
        ws_uri = canonical_uri(repo_name, "workspace", workspace)
        nodes.append(NodeContract(
            uri=ws_uri,
            kind=EntityKind.WORKSPACE,
            label=workspace,
            metadata={},
            evidence_ids=[],
        ))

        # Create Repository Node
        repo_uri = canonical_uri(repo_name, "repository", repo_name)
        nodes.append(NodeContract(
            uri=repo_uri,
            kind=EntityKind.REPOSITORY,
            label=repo_name,
            metadata={},
            evidence_ids=[],
        ))

        # Edge: Workspace contains Repository
        edges.append(EdgeContract(
            source_uri=ws_uri,
            target_uri=repo_uri,
            relationship=RelationshipKind.CONTAINS,
            evidence_id="system",
        ))

        # Document nodes
        seen_docs = set()
        for ent in entities:
            if ent.document and ent.document not in seen_docs:
                seen_docs.add(ent.document)
                doc_uri = canonical_uri(repo_name, "document", ent.document)
                nodes.append(NodeContract(
                    uri=doc_uri,
                    kind=EntityKind.MODULE,
                    label=ent.document,
                    metadata={},
                    evidence_ids=[ent.evidence_id],
                ))
                # Edge: Repository contains Document
                edges.append(EdgeContract(
                    source_uri=repo_uri,
                    target_uri=doc_uri,
                    relationship=RelationshipKind.CONTAINS,
                    evidence_id=ent.evidence_id,
                ))

        return nodes, edges
