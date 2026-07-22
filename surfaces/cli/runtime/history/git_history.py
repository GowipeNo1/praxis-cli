"""GitHistoryScanner — mines commit history into evidence-backed claims.

Every claim here answers a question a source checkout cannot: which files are
change hotspots, which files are secretly coupled (co-change), who owns a file,
and which files are chronically fixed. Claims are deterministic (stable ids,
stable sort) and carry their evidence in metadata so a human can verify them
during the quality gate without leaving the file.
"""
from __future__ import annotations

import hashlib
import itertools
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, List, Tuple

from surfaces.cli.core.git import Commit, GitProvider
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.evidence_contract import EvidenceContract
from surfaces.cli.runtime.compiler.extractors.evidence import (
    make_claim_id,
    make_evidence_id,
)

# ── Thresholds (tuned so emitted claims are meaningful, not noise) ─────────────
CHURN_MIN_COMMITS = 5          # below this, a file is not a "hotspot"
COCHANGE_MIN_SHARED = 3        # files must co-change at least this often
COCHANGE_MIN_RATIO = 0.5       # shared / min(individual) — real coupling, not incidental
OWNERSHIP_MIN_COMMITS = 4      # need enough history to claim ownership
OWNERSHIP_MIN_FRACTION = 0.6   # top author must dominate
FIX_MIN_COMMITS = 3            # chronic-fix threshold
COCHANGE_MAX_FILES_PER_COMMIT = 25  # skip sprawling commits (mass renames/reformat) for coupling

_FIX_KEYWORDS = ("fix", "bug", "hotfix", "patch", "regression", "revert", "broken")


@dataclass
class HistoryStats:
    """Raw aggregates, exposed for the CLI summary and tests."""
    commit_count: int
    file_count: int
    author_count: int


class GitHistoryScanner:
    def __init__(self, git: GitProvider, repository: str, max_commits: int = 2000):
        self._git = git
        self._repository = repository
        self._max_commits = max_commits
        self.stats: HistoryStats | None = None

    # ── public ────────────────────────────────────────────────────────────────

    def scan(self) -> List[ClaimContract]:
        commits = self._git.commit_history(self._max_commits)
        claims: List[ClaimContract] = []
        if not commits:
            self.stats = HistoryStats(0, 0, 0)
            return claims

        churn = self._file_churn(commits)
        authors_by_file = self._authors_by_file(commits)
        self.stats = HistoryStats(
            commit_count=len(commits),
            file_count=len(churn),
            author_count=len({c.author for c in commits}),
        )

        claims.extend(self._churn_claims(churn, commits))
        claims.extend(self._cochange_claims(commits, churn))
        # Ownership is vacuous in a solo repo ("sole author owns everything") —
        # only a real claim when there's more than one author to distinguish.
        if self.stats.author_count > 1:
            claims.extend(self._ownership_claims(authors_by_file))
        claims.extend(self._fix_claims(commits))

        # Deterministic order — makes the compiled brain diffable.
        claims.sort(key=lambda c: (c.predicate, c.subject, str(c.object)))
        return claims

    # ── aggregation ───────────────────────────────────────────────────────────

    @staticmethod
    def _file_churn(commits: List[Commit]) -> Counter:
        churn: Counter = Counter()
        for c in commits:
            for f in c.files:
                churn[f] += 1
        return churn

    @staticmethod
    def _authors_by_file(commits: List[Commit]) -> Dict[str, Counter]:
        by_file: Dict[str, Counter] = defaultdict(Counter)
        for c in commits:
            for f in c.files:
                by_file[f][c.author] += 1
        return by_file

    # ── claim builders ────────────────────────────────────────────────────────

    def _churn_claims(self, churn: Counter, commits: List[Commit]) -> List[ClaimContract]:
        max_churn = max(churn.values(), default=1)
        out = []
        for path, count in churn.items():
            if count < CHURN_MIN_COMMITS:
                continue
            confidence = round(min(1.0, count / max_churn), 2)
            out.append(self._claim(
                subject=path,
                predicate="is_change_hotspot",
                obj=f"{count} commits",
                confidence=confidence,
                document=path,
                fact=f"churn:{path}:{count}",
                detail={
                    "commit_count": count,
                    "human_readable": f"{path} changed in {count} commits — a change hotspot.",
                },
            ))
        return out

    def _cochange_claims(self, commits: List[Commit], churn: Counter) -> List[ClaimContract]:
        pair_counts: Counter = Counter()
        for c in commits:
            files = sorted(set(c.files))
            if len(files) < 2 or len(files) > COCHANGE_MAX_FILES_PER_COMMIT:
                continue
            for a, b in itertools.combinations(files, 2):
                pair_counts[(a, b)] += 1

        out = []
        for (a, b), shared in pair_counts.items():
            if shared < COCHANGE_MIN_SHARED:
                continue
            ratio = shared / min(churn[a], churn[b])
            if ratio < COCHANGE_MIN_RATIO:
                continue
            confidence = round(min(1.0, ratio), 2)
            out.append(self._claim(
                subject=a,
                predicate="co_changes_with",
                obj=b,
                confidence=confidence,
                document=a,
                fact=f"cochange:{a}:{b}:{shared}",
                detail={
                    "shared_commits": shared,
                    "coupling_ratio": round(ratio, 2),
                    "human_readable": (
                        f"{a} and {b} changed together in {shared} commits "
                        f"({int(ratio * 100)}% coupling) — hidden dependency."
                    ),
                },
            ))
        return out

    def _ownership_claims(self, authors_by_file: Dict[str, Counter]) -> List[ClaimContract]:
        out = []
        for path, authors in authors_by_file.items():
            total = sum(authors.values())
            if total < OWNERSHIP_MIN_COMMITS:
                continue
            top_author, top_count = authors.most_common(1)[0]
            fraction = top_count / total
            if fraction < OWNERSHIP_MIN_FRACTION:
                continue
            out.append(self._claim(
                subject=path,
                predicate="primarily_owned_by",
                obj=top_author,
                confidence=round(fraction, 2),
                document=path,
                fact=f"owner:{path}:{top_author}:{top_count}",
                detail={
                    "author_commits": top_count,
                    "total_commits": total,
                    "ownership_fraction": round(fraction, 2),
                    "human_readable": (
                        f"{top_author} authored {top_count}/{total} changes to {path} "
                        f"({int(fraction * 100)}%) — primary owner / bus-factor risk."
                    ),
                },
            ))
        return out

    def _fix_claims(self, commits: List[Commit]) -> List[ClaimContract]:
        fix_counts: Counter = Counter()
        for c in commits:
            if self._is_fix(c.subject):
                for f in c.files:
                    fix_counts[f] += 1
        out = []
        for path, count in fix_counts.items():
            if count < FIX_MIN_COMMITS:
                continue
            out.append(self._claim(
                subject=path,
                predicate="is_frequently_fixed",
                obj=f"{count} fix commits",
                confidence=round(min(1.0, count / max(fix_counts.values())), 2),
                document=path,
                fact=f"fix:{path}:{count}",
                detail={
                    "fix_commit_count": count,
                    "human_readable": f"{path} appeared in {count} fix/bug commits — instability signal.",
                },
            ))
        return out

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _is_fix(subject: str) -> bool:
        low = subject.lower()
        return any(kw in low for kw in _FIX_KEYWORDS)

    def _claim(
        self,
        *,
        subject: str,
        predicate: str,
        obj: str,
        confidence: float,
        document: str,
        fact: str,
        detail: Dict,
    ) -> ClaimContract:
        checksum = hashlib.sha256(fact.encode("utf-8")).hexdigest()
        ev = EvidenceContract(
            repository=self._repository,
            document=document,
            chunk="git-history",   # synthetic: history is not line-anchored
            start_line=0,
            end_line=0,
            checksum=checksum,
        )
        metadata = {"source": "git-history", **detail}
        return ClaimContract(
            id=make_claim_id(subject, predicate, obj),
            subject=subject,
            predicate=predicate,
            object=obj,
            confidence=confidence,
            evidence=make_evidence_id(ev),
            metadata=metadata,
        )
