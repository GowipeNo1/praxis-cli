"""GraphValidator — checks orphan/dangling links, circular deps, URI validation, and evidence existence."""
from typing import Dict, List, Set, Tuple

from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract
from surfaces.cli.core.errors import (
    GraphValidationError,
    GraphIntegrityError,
    DuplicateNodeError,
    DuplicateEdgeError,
    MissingEvidenceError,
    InvalidRelationshipError,
)


class GraphValidator:
    def validate(
        self,
        nodes: List[NodeContract],
        edges: List[EdgeContract],
    ) -> Tuple[List[str], List[str]]:
        """
        Validate graph structural constraints.
        Returns (warnings, errors). Raises exceptions for critical integrity errors.
        """
        warnings: List[str] = []
        errors: List[str] = []

        node_uris: Set[str] = set()
        for node in nodes:
            # 1. URI validation
            if not node.uri.startswith("praxis://workspace/"):
                raise GraphValidationError(f"Invalid canonical URI format: \'{node.uri}\'")
            
            # 2. Duplicate node check
            if node.uri in node_uris:
                raise DuplicateNodeError(f"Duplicate node detected: \'{node.uri}\'")
            node_uris.add(node.uri)

            # 3. Evidence check
            from surfaces.cli.runtime.index.contracts.index_contract import EntityKind
            if not node.evidence_ids and node.kind not in (EntityKind.WORKSPACE, EntityKind.REPOSITORY):
                raise MissingEvidenceError(f"Node lacks evidence provenance: '{node.uri}'")

        edge_keys: Set[Tuple[str, str, str]] = set()
        for edge in edges:
            # 4. Dangling edge check
            if edge.source_uri not in node_uris:
                raise GraphIntegrityError(f"Dangling edge: source \'{edge.source_uri}\' not in nodes.")
            if edge.target_uri not in node_uris:
                raise GraphIntegrityError(f"Dangling edge: target \'{edge.target_uri}\' not in nodes.")

            # 5. Duplicate edge check
            key = (edge.source_uri, edge.target_uri, edge.relationship.value)
            if key in edge_keys:
                warnings.append(f"Duplicate edge removed: {edge.source_uri} ➔ {edge.relationship.value} ➔ {edge.target_uri}")
            edge_keys.add(key)

            # 6. Evidence check
            if not edge.evidence_id:
                raise MissingEvidenceError(f"Edge lacks evidence ID: {edge.source_uri} ➔ {edge.target_uri}")

        # 7. Circular dependency / cycle warnings (reported, not removed)
        cycles = self._detect_cycles(nodes, edges)
        for cycle in cycles:
            warnings.append(f"Cycle detected: {' -> '.join(cycle)}")

        return warnings, errors

    def _detect_cycles(self, nodes: List[NodeContract], edges: List[EdgeContract]) -> List[List[str]]:
        # Adjacency list
        adj: Dict[str, List[str]] = {n.uri: [] for n in nodes}
        for edge in edges:
            if edge.source_uri in adj:
                adj[edge.source_uri].append(edge.target_uri)

        visited: Set[str] = set()
        stack: Set[str] = set()
        cycles: List[List[str]] = []

        def dfs(curr: str, path: List[str]) -> None:
            visited.add(curr)
            stack.add(curr)
            for neighbor in adj.get(curr, []):
                if neighbor in stack:
                    # Found cycle
                    idx = path.index(neighbor)
                    cycles.append(path[idx:] + [neighbor])
                elif neighbor not in visited:
                    dfs(neighbor, path + [neighbor])
            stack.remove(curr)

        for node in nodes:
            if node.uri not in visited:
                dfs(node.uri, [node.uri])

        return cycles
