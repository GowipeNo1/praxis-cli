"""ResponseClassifier — assigns ResponseClass deterministically."""
from __future__ import annotations
from typing import List

from surfaces.cli.runtime.response.contracts.ai_response import ResponseAction, ResponseClass


class ResponseClassifier:
    def classify(
        self,
        valid: bool,
        confidence: float,
        actions: List[ResponseAction],
        threshold: float = 0.5,
    ) -> ResponseClass:
        """Determine the ResponseClass based on validation, confidence, and actions."""
        if not valid:
            return ResponseClass.ERROR
        if confidence < threshold:
            return ResponseClass.AMBIGUOUS
        if actions:
            return ResponseClass.ACTIONABLE
        return ResponseClass.INFORMATIONAL
