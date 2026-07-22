"""ConfidenceScorer — deterministic, lexical heuristic for response confidence.

No AI is used. This is a signal, not a guarantee.
Hedging language lowers confidence; assertive language raises it.
"""
from __future__ import annotations
import re

_HEDGING = [
    r"\bmight\b", r"\bpossibly\b", r"\bperhaps\b", r"\bmaybe\b",
    r"\buncertain\b", r"\bi think\b", r"\bi believe\b",
    r"\bi('m| am) not sure\b", r"\bnot certain\b",
    r"\bapproximately\b", r"\bsomewhere around\b",
]
_ASSERTION = [
    r"\bis\b", r"\bare\b", r"\bwas\b", r"\bwere\b",
    r"\bimplemented in\b", r"\bdefined in\b", r"\blocated in\b",
    r"\bconfirmed\b", r"\bverified\b", r"\bclearly\b",
]

_HEDGE_RE = [re.compile(p, re.IGNORECASE) for p in _HEDGING]
_ASSERT_RE = [re.compile(p, re.IGNORECASE) for p in _ASSERTION]


class ConfidenceScorer:
    def score(self, raw_text: str) -> float:
        """Return a confidence in [0.0, 1.0]."""
        if not raw_text or not raw_text.strip():
            return 0.0

        # Dry-run stubs get a fixed mid-range score
        if "[dry run" in raw_text.lower():
            return 0.75

        words = len(raw_text.split())
        # Very short answers are less confident
        length_factor = min(1.0, words / 30.0)

        hedge_count = sum(len(p.findall(raw_text)) for p in _HEDGE_RE)
        assert_count = sum(len(p.findall(raw_text)) for p in _ASSERT_RE)
        total = hedge_count + assert_count

        if total == 0:
            ratio = 0.5   # neutral
        else:
            ratio = assert_count / total   # higher = more assertive

        score = (ratio * 0.6) + (length_factor * 0.4)
        return round(min(1.0, max(0.0, score)), 4)
