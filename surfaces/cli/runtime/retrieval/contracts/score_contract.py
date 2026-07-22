"""ScoreContract — represents raw provider scores and final ranked score for a URI."""
from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class ScoreContract:
    uri: str
    keyword_score: float
    vector_score: float
    graph_score: float
    symbol_score: float
    metadata_score: float
    final_score: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
