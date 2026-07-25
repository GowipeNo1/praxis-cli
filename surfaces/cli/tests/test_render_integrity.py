"""S-R7 — rendering integrity and path robustness.

What is printed is what the data says, at any terminal width, for any repo name.
Findings 22, 23, 24, 31, 35, 40, 43, 44, 45.

Gate: a repo registered as `org/name` completes build -> status -> explain ->
graph without error; help text shows `[uncited]`; no raw reprs; evidence display
verified against the stored bytes.
"""
from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from surfaces.cli.app import app
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.contracts.brain_manifest_contract import RepositorySource
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract

runner = CliRunner()


def _write_brain(brain_dir: Path, entities, claims, rels=()) -> None:
    write_artifact(
        brain_dir,
        workspace_id="ws",
        workspace_name="ws",
        repositories=[RepositorySource(id="local/x", source_commit="")],
        entities=list(entities),
        claims=list(claims),
        relationships=list(rels),
    )


def _entity(**kw) -> EntityContract:
    base = dict(
        id="e1", name="AuthService", kind="Class", repository="local/x",
        document="src/auth.py", chunk="c1", evidence_id="ev1", metadata={},
    )
    base.update(kw)
    return EntityContract(**base)


def _claim(**kw) -> ClaimContract:
    base = dict(
        id="c1", subject="privacy", predicate="requires",
        object="data must be encrypted", confidence=0.9, evidence="ev1", metadata={},
    )
    base.update(kw)
    return ClaimContract(**base)


# ── slug flattening: findings 22 + the 13-store path class ─────────────────────

def test_flatten_repo_slug_is_identity_without_separators():
    from surfaces.cli.core.paths import flatten_repo_slug
    assert flatten_repo_slug("ruff") == "ruff"
    assert flatten_repo_slug("astral-sh") == "astral-sh"


def test_flatten_repo_slug_collapses_separators_to_one_component():
    from surfaces.cli.core.paths import flatten_repo_slug
    assert "/" not in flatten_repo_slug("acme/backend")
    assert "\\" not in flatten_repo_slug("acme\\backend")
    assert flatten_repo_slug("Acme/Backend") == "acme_backend"


def test_policy_store_round_trips_org_slug_without_crash(tmp_path):
    """finding 22 — `acme/backend` used to build a nested path with no parent -> FileNotFoundError."""
    from surfaces.cli.runtime.policy.stores.policy_store import PolicyStore
    store = PolicyStore(tmp_path)
    store.persist_results("acme/backend", [], {"ok": True}, "sum1")
    # cache still hits with the same slug
    assert store.load_cached_report("acme/backend", "sum1") == []


# ── graph markup escaping: finding 23 ─────────────────────────────────────────

def test_graph_does_not_crash_on_bracketed_document(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    _write_brain(tmp_path / "brain", [_entity(document="docs/[draft] spec.md")], [])
    result = runner.invoke(app, ["graph", "AuthService"])
    assert result.exit_code == 0, result.output
    assert "[draft]" in result.output, "bracketed path was swallowed as markup"


# ── explain evidence display: findings 24 + 31 ────────────────────────────────

def test_explain_verbatim_prints_exact_stored_bytes(tmp_path, monkeypatch):
    """Gate: evidence display verified against the stored bytes."""
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    obj = "**must** use `escape` and __no__ mangling"
    _write_brain(tmp_path / "brain", [], [_claim(object=obj)])
    result = runner.invoke(app, ["explain", "privacy", "--verbatim"])
    assert result.exit_code == 0, result.output
    assert obj in result.output, "verbatim did not reproduce the stored object exactly"


def test_explain_default_preserves_content_and_drops_raw_markers(tmp_path, monkeypatch):
    """finding 24 — no falsified quote: content words survive, raw `**` markers do not."""
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    _write_brain(tmp_path / "brain", [], [_claim(object="**must** use `escape`")])
    result = runner.invoke(app, ["explain", "privacy"])
    assert result.exit_code == 0, result.output
    # every content word is preserved (nothing deleted)...
    assert "must" in result.output and "escape" in result.output
    # ...but the raw markdown emphasis markers are not shown as literal text.
    assert "**must**" not in result.output


def test_explain_default_unwraps_list_marker_and_link(tmp_path, monkeypatch):
    """finding 31 — raw markdown list/link syntax no longer leaks into the view."""
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    _write_brain(
        tmp_path / "brain", [],
        [_claim(object="- see [the policy](https://x/y) for details")],
    )
    result = runner.invoke(app, ["explain", "privacy"])
    assert result.exit_code == 0, result.output
    assert "the policy" in result.output
    assert "](https" not in result.output, "raw markdown link syntax leaked"
    assert "- see" not in result.output, "raw list marker leaked"


# ── help markup: findings 35 / 40 / 43 ────────────────────────────────────────

def test_skills_approve_help_shows_uncited_literal():
    result = runner.invoke(app, ["skills", "approve", "--help"])
    assert result.exit_code == 0, result.output
    assert "[uncited]" in result.output, "Rich swallowed the [uncited] token in help text"


def test_skills_help_shows_uncited_literal():
    result = runner.invoke(app, ["skills", "--help"])
    assert result.exit_code == 0, result.output
    assert "[uncited]" in result.output


# ── diagnostics reprs: finding 45 ─────────────────────────────────────────────

def test_doctor_connectors_has_no_raw_list_repr():
    result = runner.invoke(app, ["doctor"])
    # regardless of pass/warn, the connectors line must not print Python list syntax
    assert "['" not in result.output, "raw Python list repr in diagnostics"


# ── long-path folding: finding 44 ─────────────────────────────────────────────

def test_console_uses_soft_wrap():
    from surfaces.cli.core.console import ConsoleUI
    ui = ConsoleUI()
    assert ui.console.soft_wrap is True
    assert ui.error_console.soft_wrap is True


# ── gate integration: org/name completes the whole surface ────────────────────

def test_org_slug_completes_build_status_explain_graph(tmp_path, monkeypatch):
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(tmp_path / "brain"))
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "README.md").write_text(
        "# Demo\n\nAll deploys must be gated on a green build.\n", encoding="utf-8"
    )
    (repo / "app.py").write_text(
        "class AuthService:\n    def login(self):\n        return True\n", encoding="utf-8"
    )
    build = runner.invoke(
        app, ["build", "--docs", str(repo), "--code", str(repo), "--repo", "acme/backend"]
    )
    assert build.exit_code == 0, build.output
    for cmd in (["status"], ["explain", "auth"], ["graph", "auth"]):
        r = runner.invoke(app, cmd)
        assert r.exit_code == 0, f"{cmd} failed: {r.output}"
