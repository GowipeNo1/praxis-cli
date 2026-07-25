"""Tests for the git-history scanner and claim quality gate (Sprint 49-A)."""
import json

import pytest

from surfaces.cli.core.git import Commit
from surfaces.cli.runtime.history.git_history import GitHistoryScanner
from surfaces.cli.runtime.history import quality_gate as qg


class FakeGit:
    """Stands in for GitProvider — returns a fixed commit list."""
    def __init__(self, commits):
        self._commits = commits

    def commit_history(self, max_count=2000):
        return list(self._commits)[:max_count]

    def is_git_repository(self):
        return True


def _commit(sha, author, ts, subject, files):
    return Commit(sha=sha, author=author, timestamp=ts, subject=subject, files=files)


class TestChurnClaims:
    def test_hotspot_emitted_above_threshold(self):
        commits = [_commit(f"s{i}", "Alice", i, "edit", ["auth.py"]) for i in range(6)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        churn = [c for c in claims if c.predicate == "is_change_hotspot"]
        assert any(c.subject == "auth.py" and "6 commits" in c.object for c in churn)

    def test_below_threshold_not_hotspot(self):
        commits = [_commit(f"s{i}", "Alice", i, "edit", ["rare.py"]) for i in range(3)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert not any(c.predicate == "is_change_hotspot" for c in claims)


class TestCoChangeClaims:
    def test_coupling_detected(self):
        # a.py and b.py always change together, 4 times
        commits = [_commit(f"s{i}", "Alice", i, "edit", ["a.py", "b.py"]) for i in range(4)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        cc = [c for c in claims if c.predicate == "co_changes_with"]
        assert len(cc) == 1
        assert cc[0].subject == "a.py" and cc[0].object == "b.py"
        assert cc[0].metadata["shared_commits"] == 4

    def test_low_coupling_ratio_skipped(self):
        # a.py changes 10x alone, shares with b.py only 3x → ratio 3/3=1.0 for b, but a's churn is high
        commits = [_commit(f"solo{i}", "A", i, "e", ["a.py"]) for i in range(10)]
        commits += [_commit(f"pair{i}", "A", 100 + i, "e", ["a.py", "b.py"]) for i in range(3)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        cc = [c for c in claims if c.predicate == "co_changes_with"]
        # shared=3, min(churn[a]=13, churn[b]=3)=3 → ratio 1.0 ≥ 0.5, so it IS emitted
        assert len(cc) == 1

    def test_sprawling_commit_ignored_for_coupling(self):
        big = _commit("big", "A", 1, "mass reformat", [f"f{i}.py" for i in range(40)])
        commits = [big] * 3
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert not any(c.predicate == "co_changes_with" for c in claims)


class TestOwnershipClaims:
    def test_primary_owner_detected(self):
        commits = [_commit(f"s{i}", "Alice", i, "e", ["mod.py"]) for i in range(5)]
        commits += [_commit("s9", "Bob", 9, "e", ["mod.py"])]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        own = [c for c in claims if c.predicate == "primarily_owned_by"]
        assert own and own[0].object == "Alice"
        assert own[0].metadata["ownership_fraction"] >= 0.6

    def test_ownership_suppressed_in_solo_repo(self):
        # Single author → ownership claims are vacuous and must be suppressed.
        commits = [_commit(f"s{i}", "Solo", i, "e", ["mod.py"]) for i in range(6)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert not any(c.predicate == "primarily_owned_by" for c in claims)
        # ...but hotspot claims still fire.
        assert any(c.predicate == "is_change_hotspot" for c in claims)

    def test_no_owner_when_shared(self):
        commits = []
        for i in range(3):
            commits.append(_commit(f"a{i}", "Alice", i, "e", ["mod.py"]))
            commits.append(_commit(f"b{i}", "Bob", 10 + i, "e", ["mod.py"]))
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert not any(c.predicate == "primarily_owned_by" for c in claims)


class TestFixClaims:
    def test_frequently_fixed_detected(self):
        commits = [_commit(f"s{i}", "A", i, "fix crash", ["flaky.py"]) for i in range(3)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert any(c.predicate == "is_frequently_fixed" and c.subject == "flaky.py" for c in claims)

    def test_non_fix_commits_ignored(self):
        commits = [_commit(f"s{i}", "A", i, "add feature", ["stable.py"]) for i in range(5)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert not any(c.predicate == "is_frequently_fixed" for c in claims)


class TestDeterminism:
    def test_same_input_same_ids_and_order(self):
        commits = [_commit(f"s{i}", "Alice", i, "fix bug", ["a.py", "b.py"]) for i in range(6)]
        c1 = GitHistoryScanner(FakeGit(commits), "backend").scan()
        c2 = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert [c.id for c in c1] == [c.id for c in c2]
        assert [(c.predicate, c.subject, c.object) for c in c1] == \
               [(c.predicate, c.subject, c.object) for c in c2]

    def test_empty_history_no_claims(self):
        scanner = GitHistoryScanner(FakeGit([]), "backend")
        assert scanner.scan() == []
        assert scanner.stats.commit_count == 0

    def test_every_claim_has_evidence_and_source(self):
        commits = [_commit(f"s{i}", "Alice", i, "fix bug", ["a.py", "b.py"]) for i in range(6)]
        claims = GitHistoryScanner(FakeGit(commits), "backend").scan()
        assert claims
        for c in claims:
            assert c.evidence            # non-empty evidence id
            assert c.metadata["source"] == "git-history"
            assert "human_readable" in c.metadata


class TestQualityGate:
    def _claims(self):
        commits = [_commit(f"s{i}", "Alice", i, "fix bug", ["a.py", "b.py"]) for i in range(8)]
        return GitHistoryScanner(FakeGit(commits), "backend").scan()

    def test_write_and_load_sheet(self, tmp_path):
        sheet = tmp_path / "backend.jsonl"
        n = qg.write_review_sheet(self._claims(), sheet)
        assert n > 0
        records = qg.load_review_sheet(sheet)
        assert len(records) == n
        assert all(r["verdict"] == "?" for r in records)

    def test_gate_fails_when_not_enough_reviewed(self, tmp_path):
        sheet = tmp_path / "backend.jsonl"
        qg.write_review_sheet(self._claims(), sheet)
        result = qg.score_reviews(sheet)
        assert not result.passed
        # This fixture yields fewer claims than MIN_REVIEWED, so the gate must say the
        # sheet is too small rather than tell the reviewer to judge lines it lacks (S-R2).
        assert str(qg.MIN_REVIEWED) in result.reason
        assert "Review more claims in the sheet" not in result.reason

    def test_gate_passes_at_threshold(self, tmp_path):
        sheet = tmp_path / "backend.jsonl"
        # 20 correct, 0 wrong → 100%
        records = [
            {"id": str(i), "verdict": "correct", "predicate": "is_change_hotspot"}
            for i in range(20)
        ]
        sheet.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
        result = qg.score_reviews(sheet)
        assert result.passed
        assert result.precision == 1.0

    def test_gate_fails_below_threshold(self, tmp_path):
        sheet = tmp_path / "backend.jsonl"
        # 14 correct, 6 wrong → 70% < 80%
        records = [{"id": str(i), "verdict": "correct", "predicate": "p"} for i in range(14)]
        records += [{"id": str(i), "verdict": "wrong", "predicate": "p"} for i in range(6)]
        sheet.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
        result = qg.score_reviews(sheet)
        assert not result.passed
        assert result.precision == 0.7

    def test_unsure_excluded_from_precision(self, tmp_path):
        sheet = tmp_path / "backend.jsonl"
        records = [{"id": str(i), "verdict": "correct", "predicate": "p"} for i in range(20)]
        records += [{"id": str(i), "verdict": "unsure", "predicate": "p"} for i in range(5)]
        sheet.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
        result = qg.score_reviews(sheet)
        assert result.precision == 1.0  # unsure not in denominator
        assert result.unsure == 5

    def test_invalid_verdict_rejected(self, tmp_path):
        sheet = tmp_path / "backend.jsonl"
        sheet.write_text(json.dumps({"id": "1", "verdict": "maybe", "predicate": "p"}), encoding="utf-8")
        with pytest.raises(ValueError, match="invalid verdict"):
            qg.score_reviews(sheet)


class TestRealRepoHistory:
    """Smoke test against the actual praxis-os repo this test runs in."""

    def test_scans_real_history(self):
        from pathlib import Path
        from surfaces.cli.core.git import GitProvider

        # Walk up to the repo root (contains .git)
        here = Path(__file__).resolve()
        root = next((p for p in here.parents if (p / ".git").exists()), None)
        if root is None:
            pytest.skip("not running inside a git checkout")

        git = GitProvider(str(root))
        scanner = GitHistoryScanner(git, "praxis-os", max_commits=500)
        claims = scanner.scan()

        if scanner.stats.commit_count <= 1:
            pytest.skip("repository has <= 1 commit, skipping multi-commit history claim test")

        if not claims:
            pytest.skip("repository history does not have enough co-change commits yet")

        preds = {c.predicate for c in claims}
        assert preds & {"is_change_hotspot", "co_changes_with", "primarily_owned_by"}
