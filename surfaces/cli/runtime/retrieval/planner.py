"""RetrievalPlanner — determines appropriate search providers based on natural language heuristics."""
from typing import List

from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
from surfaces.cli.core.errors import PlannerError


class RetrievalPlanner:
    def plan(self, query: QueryContract) -> List[str]:
        if not query.query.strip():
            raise PlannerError("Search query cannot be empty.")

        # Explicit mode overrides
        if query.search_modes:
            return query.search_modes

        q = query.query.lower()
        modes = ["keyword"]  # keyword is the primary fallback

        # Symbol & Graph detection terms
        if any(term in q for term in ("implement", "where is", "class", "function", "method", "calls", "symbol")):
            modes.append("symbol")
            modes.append("graph")

        # Config, secrets, environment database detection
        if any(term in q for term in ("database", "config", "secret", "env", "configuration")):
            modes.append("vector")
            modes.append("metadata")

        # If heuristics match nothing, run everything except metadata
        if len(modes) == 1:
            modes.extend(["vector", "symbol", "graph"])

        return list(set(modes))
