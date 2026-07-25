"""S-R2 — nothing user-facing states a fact the code cannot produce.

Same honesty class as the 0.1.9 `ask` confidence fix (test_ask_honesty.py): a number
printed without a measurement behind it is a fabrication, even when it is 0.

Covered here:
  * `history gate` printed "Precision: 0%" computed from zero judged claims, and told
    the reviewer to judge more claims than the sheet contains.
  * `brain inspect <term>` printed the capped hit count as if it were the total.
  * `config list` printed a hardcoded `version = "0.1.0"` unrelated to the installed
    package.
  * the vector retrieval tier is a substring-matching stub whose score is always 1.0 —
    `debug retrieve serve` surfaced it as a measured "Semantic Match".
  * README / partner-kit / privacy docs must only show commands and options that exist.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from surfaces.cli.app import app
from surfaces.cli.runtime.brain.artifact import write_artifact
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.history.quality_gate import (
    MIN_REVIEWED,
    score_reviews,
    write_review_sheet,
)

runner = CliRunner()

REPO_ROOT = Path(__file__).resolve().parents[3]  # praxis-cli/
DOCS = [
    REPO_ROOT / "README.md",
    REPO_ROOT / "docs" / "DESIGN_PARTNER_KIT.md",
    REPO_ROOT / "docs" / "PRIVACY_AND_SECURITY.md",
]
_docs_present = pytest.mark.skipif(
    not all(p.exists() for p in DOCS),
    reason="docs are not shipped inside the wheel",
)


# ── history gate: no precision without judged claims ──────────────────────────

def _claim(i: int) -> ClaimContract:
    return ClaimContract(
        id=f"c{i}", subject="repo", predicate="requires", object=f"rule {i}",
        confidence=0.9, evidence=f"ev{i}", metadata={},
    )


def test_gate_reports_no_precision_when_nothing_was_judged(tmp_path):
    """0 judged claims means the metric is unknown, not 0%."""
    sheet = tmp_path / "review.jsonl"
    write_review_sheet([_claim(i) for i in range(MIN_REVIEWED + 5)], sheet)  # all verdict "?"
    result = score_reviews(sheet)

    assert result.judged == 0
    assert result.precision_display == "n/a (0 judged)"
    assert result.to_dict()["precision"] is None, "0.0 reads as a measured 0% precision"
    assert not result.passed


def test_gate_does_not_ask_for_more_claims_than_the_sheet_holds(tmp_path):
    """A 3-claim sheet can never reach a 20-claim minimum; saying 'review more claims
    in the sheet' sends the reviewer looking for lines that do not exist."""
    sheet = tmp_path / "review.jsonl"
    write_review_sheet([_claim(i) for i in range(3)], sheet)
    result = score_reviews(sheet)

    assert "3" in result.reason and str(MIN_REVIEWED) in result.reason
    assert "Review more claims in the sheet" not in result.reason


def test_gate_still_reports_a_real_precision(tmp_path):
    """The honest path is unchanged: judged claims still produce the metric."""
    sheet = tmp_path / "review.jsonl"
    write_review_sheet([_claim(i) for i in range(MIN_REVIEWED)], sheet)
    lines = sheet.read_text(encoding="utf-8").splitlines()
    sheet.write_text(
        "\n".join(ln.replace('"verdict": "?"', '"verdict": "correct"') for ln in lines),
        encoding="utf-8",
    )
    result = score_reviews(sheet)

    assert result.judged == MIN_REVIEWED
    assert result.precision_display == "100%"
    assert result.to_dict()["precision"] == 1.0
    assert result.passed


def test_scan_does_not_send_you_to_review_an_empty_sheet(tmp_path, monkeypatch):
    """`history scan` on a repo that yielded nothing printed an empty "Sample:" header
    and told the user to mark verdicts in a sheet with no lines."""
    from unittest.mock import MagicMock

    from surfaces.cli.commands.history import app as history_app

    service = MagicMock()
    service.scan.return_value = ([], MagicMock(commit_count=0, file_count=0, author_count=0))
    service.write_review.return_value = tmp_path / "empty.jsonl"
    monkeypatch.setattr(
        "surfaces.cli.commands.history.container.get_history_service", lambda: service
    )
    result = runner.invoke(history_app, ["scan", "demorepo"])

    assert result.exit_code == 0, result.output
    assert "Sample:" not in result.output
    assert "mark each line's verdict" not in result.output
    assert "Nothing to review" in result.output


# ── brain inspect: a capped list is not a total ───────────────────────────────

def _seed_brain(tmp_path, monkeypatch, n_claims: int):
    brain = tmp_path / "brain"
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain))
    write_artifact(
        brain, workspace_id="ws", workspace_name="ws", repositories=[],
        entities=[EntityContract(id="e1", name="AuthService", kind="Class",
                                 repository="repo", document="src/auth.py",
                                 chunk="c1", evidence_id="ev1", metadata={})],
        claims=[ClaimContract(id=f"cl{i}", subject="repo", predicate="requires",
                              object=f"auth rule {i}", confidence=0.9,
                              evidence="ev1", metadata={})
                for i in range(n_claims)],
        relationships=[],
    )


def test_brain_inspect_says_how_many_it_is_showing_of_the_total(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch, n_claims=35)
    result = runner.invoke(app, ["brain", "inspect", "auth rule"])
    assert result.exit_code == 0, result.output
    assert "35" in result.output, "the capped count was printed as the total"
    assert re.search(r"showing\s+20\s+of\s+35", result.output), result.output


def test_brain_inspect_does_not_say_showing_when_nothing_is_capped(tmp_path, monkeypatch):
    _seed_brain(tmp_path, monkeypatch, n_claims=3)
    result = runner.invoke(app, ["brain", "inspect", "auth rule"])
    assert result.exit_code == 0, result.output
    assert "showing" not in result.output.lower()


# ── config list: the version is the installed one ─────────────────────────────

def test_config_list_reports_the_installed_version(tmp_path, monkeypatch):
    from surfaces.cli.services.update_service import current_version

    monkeypatch.setattr(
        "surfaces.cli.core.paths.get_config_path", lambda: tmp_path / "config.json"
    )
    result = runner.invoke(app, ["config", "list"])
    assert result.exit_code == 0, result.output
    assert f"version: {current_version()}" in result.output


def test_config_list_version_survives_a_stale_persisted_value(tmp_path, monkeypatch):
    """A config.json written by an older release must not make `config list` lie."""
    from surfaces.cli.services.update_service import current_version

    cfg = tmp_path / "config.json"
    cfg.write_text('{"version": "0.0.1-stale", "logging_level": "INFO"}', encoding="utf-8")
    monkeypatch.setattr("surfaces.cli.core.paths.get_config_path", lambda: cfg)

    result = runner.invoke(app, ["config", "list"])
    assert result.exit_code == 0, result.output
    assert "0.0.1-stale" not in result.output
    assert f"version: {current_version()}" in result.output

    # `config get` is a sibling reader of the same field — fixing only `list` left the
    # phantom version live on this command (and on disk).
    got = runner.invoke(app, ["config", "get", "version"])
    assert got.exit_code == 0, got.output
    assert got.output.strip() == current_version()


def test_config_refuses_to_set_the_derived_version(tmp_path):
    """A settable `version` is a fabricated number waiting to happen."""
    from surfaces.cli.core.config import ConfigRepository
    from surfaces.cli.core.errors import ValidationError
    from surfaces.cli.services.config_service import ConfigService

    service = ConfigService(ConfigRepository(config_path=tmp_path / "config.json"))
    with pytest.raises(ValidationError, match="derived"):
        service.set_value("version", "9.9.9")


# ── retrieval: the vector tier is a stub and must say so ──────────────────────

def test_vector_retrieval_labels_itself_a_stub():
    """VectorProvider.search returns a hardcoded score of 1.0 for a substring match
    (runtime/index/providers/vector.py reports provider 'mock-local'). Surfacing that
    as "Semantic Match" presents an unmeasured constant as a similarity score."""
    from unittest.mock import MagicMock

    from surfaces.cli.runtime.retrieval.contracts.query_contract import QueryContract
    from surfaces.cli.runtime.retrieval.providers.vector import VectorRetrievalProvider

    index_service = MagicMock()
    index_service._manager.get.return_value.search.return_value = [
        {"id": "src/auth.py::AuthService", "score": 1.0}
    ]
    results = VectorRetrievalProvider(index_service).search("repo", QueryContract(query="auth"))

    assert len(results) == 1
    assert "Semantic Match" != results[0].evidence
    assert "stub" in results[0].evidence.lower(), results[0].evidence


# ── docs: every command string exists and behaves as written ──────────────────

_CMD = re.compile(r"praxis\s+([a-z][a-z-]*)((?:\s+--?[a-z][a-z-]*)*)")


def _registered_commands() -> set:
    from typer.main import get_command

    return set(get_command(app).commands.keys())


def _documented_commands(doc: Path):
    """Yield (line_no, subcommand) for every `praxis <sub>` shown as CODE — fenced
    blocks and inline backticks. Prose ("your praxis gateway") is not a command."""
    fenced = False
    for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        spans = [line] if fenced else re.findall(r"`([^`]+)`", line)
        for span in spans:
            for m in _CMD.finditer(span):
                yield n, m.group(1)


@_docs_present
def test_docs_only_name_commands_that_exist():
    known = _registered_commands()
    missing = [
        f"{doc.name}:{n}: praxis {sub}"
        for doc in DOCS
        for n, sub in _documented_commands(doc)
        if sub not in known
    ]
    assert not missing, "docs name commands that do not exist:\n" + "\n".join(missing)


@_docs_present
def test_every_local_path_the_privacy_doc_lists_is_one_the_code_writes():
    """§4 listed `~/.praxis/telemetry.json`, which nothing creates, and a credentials
    path (`~/.praxis/credentials.json`) that is off by one directory. A documented file
    layout has to be greppable in the source that produces it."""
    priv = (REPO_ROOT / "docs" / "PRIVACY_AND_SECURITY.md").read_text(encoding="utf-8")
    table = priv.split("## 4. Local storage", 1)[1].split("\n## ", 1)[0]
    leaves = {
        m.group(1)
        for m in re.finditer(r"`[^`]*?([A-Za-z_][\w.-]*\.(?:json|toml|jsonl))`", table)
    }
    assert leaves, "the local-storage table lists no files — update this test"

    pkg = Path(__file__).resolve().parents[1]
    sources = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in pkg.rglob("*.py")
        if "__pycache__" not in p.parts and p.parent.name != "tests"
    )
    unwritten = sorted(leaf for leaf in leaves if leaf not in sources)
    assert not unwritten, (
        "the privacy doc names files no production code writes: " + ", ".join(unwritten)
    )


@_docs_present
def test_kit_never_shows_a_value_taking_option_without_its_value():
    """`--docs` is `typer.Option(None, ...)` typed `Path` — bare `praxis build --docs`
    exits 2 with "Option '--docs' requires an argument"."""
    kit = (REPO_ROOT / "docs" / "DESIGN_PARTNER_KIT.md").read_text(encoding="utf-8")
    for bad in re.finditer(r"praxis build --docs(?![^\S\n]+(?:[.<~/]|[A-Za-z]:))", kit):
        pytest.fail(f"`{bad.group(0)}` is documented without the path the option requires")


@_docs_present
def test_no_doc_claims_build_prints_a_metric_it_does_not_print():
    """build prints entities/claims/skills, the brain hash, and elapsed time — no TTFCS."""
    build_src = (Path(__file__).resolve().parents[1] / "commands" / "build.py").read_text(
        encoding="utf-8"
    )
    assert "TTFCS" not in build_src
    kit = (REPO_ROOT / "docs" / "DESIGN_PARTNER_KIT.md").read_text(encoding="utf-8")
    assert "Printed by `build`" not in kit


@_docs_present
def test_readme_graph_sample_is_shaped_like_real_graph_output():
    """graph.py renders `└── <type> → <name>`; relationship types come from
    source_ast.py and are only `contains` / `inherits`. A sample showing `imports`
    as an edge, or an edge without the arrow, is output the code cannot emit."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    sample = re.findall(r"^\s*└──.*$", readme, re.MULTILINE)
    assert sample, "README no longer shows a graph sample — update this test"
    for line in sample:
        assert "→" in line, f"real edges render with an arrow: {line!r}"
        assert "imports" not in line, (
            f"`imports` is a claim predicate, never a relationship edge: {line!r}"
        )
