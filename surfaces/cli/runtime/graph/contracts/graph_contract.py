"""
GraphContract — encapsulates compiled Knowledge Graph structure.
Includes the canonical Traversal API for parents, children, paths, and stats.
"""
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Set

from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract


@dataclass
class GraphContract:
    repository: str
    nodes: Dict[str, NodeContract]  # URI -> Node mapping
    edges: List[EdgeContract]
    statistics: Dict[str, Any]
    schema_version: str = "1.0"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repository": self.repository,
            "nodes": {k: v.to_dict() for k, v in self.nodes.items()},
            "edges": [e.to_dict() for e in self.edges],
            "statistics": self.statistics,
            "schema_version": self.schema_version,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphContract":
        nodes = {k: NodeContract.from_dict(v) for k, v in data.get("nodes", {}).items()}
        edges = [EdgeContract.from_dict(e) for e in data.get("edges", [])]
        return cls(
            repository=data["repository"],
            nodes=nodes,
            edges=edges,
            statistics=data.get("statistics", {}),
            schema_version=data.get("schema_version", "1.0"),
        )

    # ── Traversal API ─────────────────────────────────────────────────────────

    def exists(self, uri: str) -> bool:
        return uri in self.nodes

    def lookup(self, uri: str) -> Optional[NodeContract]:
        return self.nodes.get(uri)

    def neighbors(self, uri: str) -> List[str]:
        """Return all adjacent node URIs (incoming or outgoing)."""
        adj = set()
        for edge in self.edges:
            if edge.source_uri == uri:
                adj.add(edge.target_uri)
            elif edge.target_uri == uri:
                adj.add(edge.source_uri)
        return sorted(adj)

    def parents(self, uri: str) -> List[str]:
        """Return incoming node URIs (sources of edges pointing to uri)."""
        parents_set = set()
        for edge in self.edges:
            if edge.target_uri == uri:
                parents_set.add(edge.source_uri)
        return sorted(parents_set)

    def children(self, uri: str) -> List[str]:
        """Return outgoing node URIs (targets of edges starting from uri)."""
        children_set = set()
        for edge in self.edges:
            if edge.source_uri == uri:
                children_set.add(edge.target_uri)
        return sorted(children_set)

    def path(self, source: str, target: str) -> List[str]:
        """
        Find the shortest unweighted path from source URI to target URI
        using Breadth-First Search (BFS). Returns list of URIs or empty list if no path.
        """
        if source not in self.nodes or target not in self.nodes:
            return []
        if source == target:
            return [source]

        # BFS queue storing (current_node, path_taken)
        queue = [(source, [source])]
        visited = {source}

        while queue:
            curr, path = queue.pop(0)
            for child in self.children(curr):
                if child == target:
                    return path + [child]
                if child not in visited:
                    visited.add(child)
                    queue.append((child, path + [child]))

        return []
