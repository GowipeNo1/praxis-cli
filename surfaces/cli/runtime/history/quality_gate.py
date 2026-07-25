"""Claim quality gate — the Sprint 49-A validation harness.

The gate decides whether git-history claims are good enough to build the whole
distribution pipeline on top of. It does NOT auto-judge correctness (a human
does that); it manages the review sheet and computes the pass/fail metric.

Flow:
  1. write_review_sheet(claims, path)      → JSONL, one claim per line, verdict="?"
  2. <human edits each line's verdict to "correct" | "wrong" | "unsure">
  3. score_reviews(path)                   → GateResult(precision, passed, ...)

Gate passes when precision >= PRECISION_THRESHOLD over a minimum sample.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from surfaces.cli.runtime.contracts.claim_contract import ClaimContract

PRECISION_THRESHOLD = 0.80     # Sprint 49-A gate
MIN_REVIEWED = 20              # need a meaningful sample before the metric counts

_VERDICT_CORRECT = "correct"
_VERDICT_WRONG = "wrong"
_VERDICT_UNSURE = "unsure"
_VERDICT_PENDING = "?"
_VALID_VERDICTS = {_VERDICT_CORRECT, _VERDICT_WRONG, _VERDICT_UNSURE, _VERDICT_PENDING}


@dataclass
class GateResult:
    total: int
    reviewed: int
    correct: int
    wrong: int
    unsure: int
    precision: float
    threshold: float
    passed: bool
    reason: str
    by_predicate: Dict[str, Dict[str, int]] = field(default_factory=dict)

    @property
    def judged(self) -> int:
        """Claims the reviewer actually ruled on — the precision denominator."""
        return self.correct + self.wrong

    @property
    def precision_display(self) -> str:
        """Precision as text. With nothing judged the metric is UNKNOWN, not 0% —
        rendering `0.0` as "0%" states a measurement no one made."""
        return f"{self.precision:.0%}" if self.judged else "n/a (0 judged)"

    def to_dict(self) -> Dict:
        return {
            "total": self.total,
            "reviewed": self.reviewed,
            "correct": self.correct,
            "wrong": self.wrong,
            "unsure": self.unsure,
            "precision": round(self.precision, 3) if self.judged else None,
            "threshold": self.threshold,
            "passed": self.passed,
            "reason": self.reason,
            "by_predicate": self.by_predicate,
        }


def write_review_sheet(claims: List[ClaimContract], path: Path) -> int:
    """Write claims to a JSONL review sheet. Returns the number written.

    Each line is a compact, human-reviewable record: the reviewer reads
    `statement`, verifies it against the repo, and sets `verdict`.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for c in claims:
            record = {
                "id": c.id,
                "verdict": _VERDICT_PENDING,
                "predicate": c.predicate,
                "confidence": c.confidence,
                "statement": c.metadata.get("human_readable", f"{c.subject} {c.predicate} {c.object}"),
                "subject": c.subject,
                "object": c.object,
                "evidence": {k: v for k, v in c.metadata.items() if k != "human_readable"},
            }
            fh.write(json.dumps(record) + "\n")
    return len(claims)


def load_review_sheet(path: Path) -> List[Dict]:
    if not path.exists():
        raise FileNotFoundError(f"No review sheet at {path}. Run `praxis history scan` first.")
    records = []
    with open(path, "r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Corrupt review sheet at line {line_no}: {exc}")
            verdict = rec.get("verdict", _VERDICT_PENDING)
            if verdict not in _VALID_VERDICTS:
                raise ValueError(
                    f"Line {line_no}: invalid verdict '{verdict}'. "
                    f"Use one of: {_VERDICT_CORRECT}, {_VERDICT_WRONG}, {_VERDICT_UNSURE}."
                )
            records.append(rec)
    return records


def score_reviews(path: Path) -> GateResult:
    """Compute precision over reviewed claims and decide pass/fail.

    Precision = correct / (correct + wrong). Unsure and pending are excluded
    from the denominator (they aren't evidence either way).
    """
    records = load_review_sheet(path)
    total = len(records)

    correct = wrong = unsure = 0
    by_predicate: Dict[str, Dict[str, int]] = {}
    for rec in records:
        v = rec.get("verdict", _VERDICT_PENDING)
        pred = rec.get("predicate", "unknown")
        bucket = by_predicate.setdefault(pred, {"correct": 0, "wrong": 0, "unsure": 0})
        if v == _VERDICT_CORRECT:
            correct += 1
            bucket["correct"] += 1
        elif v == _VERDICT_WRONG:
            wrong += 1
            bucket["wrong"] += 1
        elif v == _VERDICT_UNSURE:
            unsure += 1
            bucket["unsure"] += 1

    judged = correct + wrong
    reviewed = correct + wrong + unsure
    precision = (correct / judged) if judged else 0.0

    if judged < MIN_REVIEWED:
        passed = False
        if total < MIN_REVIEWED:
            # Don't send the reviewer looking for lines the sheet does not contain.
            reason = (
                f"The sheet holds only {total} claim(s); the gate needs {MIN_REVIEWED} "
                f"judged. Scan more history first."
            )
        else:
            reason = (
                f"Not enough judged claims: {judged}/{MIN_REVIEWED} minimum. "
                f"Review more claims in the sheet."
            )
    elif precision >= PRECISION_THRESHOLD:
        passed = True
        reason = f"Precision {precision:.0%} >= {PRECISION_THRESHOLD:.0%} threshold."
    else:
        passed = False
        reason = (
            f"Precision {precision:.0%} < {PRECISION_THRESHOLD:.0%} threshold. "
            f"Iterate the scanner before proceeding to Sprint 49-B."
        )

    return GateResult(
        total=total,
        reviewed=reviewed,
        correct=correct,
        wrong=wrong,
        unsure=unsure,
        precision=precision,
        threshold=PRECISION_THRESHOLD,
        passed=passed,
        reason=reason,
        by_predicate=by_predicate,
    )
