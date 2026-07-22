"""
GraphBuilder — compiles nodes & edges from registered providers, running
validation and optimization before persisting Graph IR.
"""
from typing import List, Tuple

from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.graph.contracts.graph_contract import GraphContract
from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract
from surfaces.cli.runtime.graph.registry import GraphRegistry
from surfaces.cli.runtime.graph.validator import GraphValidator
from surfaces.cli.runtime.graph.optimizer import GraphOptimizer


class GraphBuilder:
    def __init__(self, registry: GraphRegistry) -> None:
        self._registry = registry
        self._validator = GraphValidator()
        self._optimizer = GraphOptimizer()

    def build(
        self,
        repo_name: str,
        workspace: str,
        entities: List[EntityContract],
        claims: List[ClaimContract],
        relationships: List[RelationshipContract],
    ) -> GraphContract:
        """Run all registered providers, validates, optimizes, and returns the GraphContract."""
        nodes: List[NodeContract] = []
        edges: List[EdgeContract] = []

        # Build elements from all providers
        for provider in self._registry.providers():
            prov_nodes, prov_edges = provider.build(
                repo_name, workspace, entities, claims, relationships
            )
            nodes.extend(prov_nodes)
            edges.extend(prov_edges)

        # Validate
        self._validator.validate(nodes, edges)

        # Optimize (merges nodes, sorts edges)
        optimized_nodes, optimized_edges = self._optimizer.optimize(nodes, edges)

        # Calculate Statistics
        statistics = self._calculate_statistics(optimized_nodes, optimized_edges)

        return GraphContract(
            repository=repo_name,
            nodes=optimized_nodes,
            edges=optimized_edges,
            statistics=statistics,
        )

    def _calculate_statistics(
        self,
        nodes: dict,
        edges: List[EdgeContract],
    ) -> dict:
        """Calculate graph metrics: cycles, isolated nodes, connected components, depth."""
        isolated = 0
        connected_nodes = set()
        for e in edges:
            connected_nodes.add(e.source_uri)
            connected_nodes.add(e.target_uri)

        isolated = len(set(nodes.keys()) - connected_nodes)

        # Cycles & connected components
        cycles_count = len(self._validator._detect_cycles(list(nodes.values()), edges))
        cc_count = self._connected_components_count(nodes, edges)

        return {
            "nodes": len(nodes),
            "edges": len(edges),
            "connected_components": cc_count,
            "isolated_nodes": isolated,
            "cycles": cycles_count,
            "max_depth": self._calculate_max_depth(nodes, edges),
        }

    def _connected_components_count(self, nodes: dict, edges: List[EdgeContract]) -> int:
        # Build undirected adjacency
        adj = {n: set() for n in nodes}
        for e in edges:
            if e.source_uri in adj and e.target_uri in adj:
                adj[e.source_uri].add(e.target_uri)
                adj[e.target_uri].add(e.source_uri)

        visited = set()
        count = 0

        def dfs(curr):
            visited.add(curr)
            for neighbor in adj.get(curr, []):
                if neighbor not in visited:
                    dfs(neighbor)

        for node in nodes:
            if node not in visited:
                dfs(node)
                count += 1
        return count

    def _calculate_max_depth(self, nodes: dict, edges: List[EdgeContract]) -> int:
        """Estimate the longest path length in the graph via BFS/DFS tree depth."""
        if not nodes:
            return 0
        # Build directed adjacency
        adj = {n: set() for n in nodes}
        for e in edges:
            if e.source_uri in adj:
                adj[e.source_uri].add(e.target_uri)

        memo = {}
        def get_depth(curr):
            if curr in memo:
                return memo[curr]
            children = adj.get(curr, [])
            if not children:
                return 1
            # Prevent infinite loops in cycles by setting depth limit or tracking visited
            memo[curr] = 1  # temporary
            max_c = 0
            for child in children:
                # avoid cycles in path counting
                if child not in memo or memo[child] > 0:
                    max_c = max(max_c, get_depth(child))
            memo[curr] = max_c + 1
            return memo[curr]

        max_depth = 0
        for node in nodes:
            max_depth = max(max_depth, get_depth(node))
        return max_depth
