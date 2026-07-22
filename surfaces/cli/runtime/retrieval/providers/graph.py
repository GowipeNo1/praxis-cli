"""GraphRetrievalProvider — traverses knowledge graph to expand queries."""
from typing import List

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult
from surfaces.cli.runtime.services.graph_service import GraphService


class GraphRetrievalProvider:
    provider_name: str = "graph"

    def __init__(self, graph_service: GraphService) -> None:
        self._graph_service = graph_service

    def search(self, repo_name: str, query: QueryContract) -> List[RetrievalResult]:
        if not self._graph_service.exists(repo_name):
            return []
        try:
            graph = self._graph_service.load_graph(repo_name)
        except Exception:
            return []

        results = []
        # Find exact matches in node labels to initiate graph expansion
        q = query.query.lower()
        start_nodes = [node for node in graph.nodes.values() if q in node.label.lower() or q in node.uri.lower()]
        
        for node in start_nodes:
            # Neighborhood expansion (BFS 1-step)
            results.append(RetrievalResult(
                uri=node.uri,
                score=1.0,
                evidence="Graph direct match",
                source="graph",
                metadata=node.metadata,
            ))
            for child in graph.children(node.uri):
                results.append(RetrievalResult(
                    uri=child,
                    score=0.8,
                    evidence=f"Graph child of {node.label}",
                    source="graph",
                    metadata={},
                ))
            for parent in graph.parents(node.uri):
                results.append(RetrievalResult(
                    uri=parent,
                    score=0.8,
                    evidence=f"Graph parent of {node.label}",
                    source="graph",
                    metadata={},
                ))

        return results
