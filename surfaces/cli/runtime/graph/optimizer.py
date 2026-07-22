"""GraphOptimizer — merges node duplicates, sorts edges, compresses metadata, and enforces stable order."""
from typing import Dict, List, Set, Tuple

from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract


class GraphOptimizer:
    def optimize(
        self,
        nodes: List[NodeContract],
        edges: List[EdgeContract],
    ) -> Tuple[Dict[str, NodeContract], List[EdgeContract]]:
        """
        Merge duplicate nodes, sort edges, compress metadata, and return optimized graph elements.
        """
        # 1. Merge duplicate nodes and compress metadata
        merged_nodes: Dict[str, NodeContract] = {}
        for node in nodes:
            # Compress metadata (strip empty keys)
            compressed_meta = {k: v for k, v in node.metadata.items() if v is not None and v != ""}
            
            if node.uri in merged_nodes:
                existing = merged_nodes[node.uri]
                # Merge evidence
                combined_evidence = sorted(list(set(existing.evidence_ids + node.evidence_ids)))
                # Merge metadata
                merged_meta = {**existing.metadata, **compressed_meta}
                merged_nodes[node.uri] = NodeContract(
                    uri=node.uri,
                    kind=node.kind,
                    label=node.label,
                    metadata=merged_meta,
                    evidence_ids=combined_evidence,
                )
            else:
                merged_nodes[node.uri] = NodeContract(
                    uri=node.uri,
                    kind=node.kind,
                    label=node.label,
                    metadata=compressed_meta,
                    evidence_ids=node.evidence_ids,
                )

        # 2. De-duplicate and sort edges (stable ordering)
        seen_edges: Set[Tuple[str, str, str]] = set()
        unique_edges: List[EdgeContract] = []

        for edge in edges:
            key = (edge.source_uri, edge.target_uri, edge.relationship.value)
            if key not in seen_edges:
                seen_edges.add(key)
                unique_edges.append(edge)

        # Sort edges deterministically
        sorted_edges = sorted(
            unique_edges,
            key=lambda e: (e.source_uri, e.target_uri, e.relationship.value)
        )

        return merged_nodes, sorted_edges
