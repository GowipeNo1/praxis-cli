"""S10 — code-architecture brain gates (praxis-cli).

A repo's *source* compiles to a faithful architecture graph (contains/imports/
inherits/calls) that merges with docs conventions into one sealed brain:

  1. every code claim's `object` is a verbatim substring of its evidence chunk
     (ADR-0001) and carries a `<relpath>#L..` permalink in metadata.evidence_url;
     all four architecture predicates appear.
  2. a docs-free repo still seals a genuine (architecture) brain.
  3. code + docs merge into ONE brain carrying both claim kinds.
"""
from __future__ import annotations

import re
from pathlib import Path

from typer.testing import CliRunner

CODE_PREDICATES = {"contains", "imports", "inherits", "calls"}
_URL_RE = re.compile(r".+#L\d+(-L\d+)?$")

# Designed so each chunk is an independently parseable unit yielding all four
# predicates: preamble (imports) · a class with a body (contains + inherits) ·
# a function with a call (contains + calls).
_FIXTURE_PY = (
    "import os\n"
    "from collections import OrderedDict\n"
    "\n"
    "\n"
    "class Animal(Base):\n"
    '    kingdom = "animalia"\n'
    "\n"
    "\n"
    "def greet(name):\n"
    "    print(name)\n"
)

_FIXTURE_MD = (
    "# Contributing\n"
    "\n"
    "All pull requests must be reviewed before merging.\n"
    "\n"
    "Contributors must sign every commit.\n"
)


def _write(dirpath: Path, name: str, content: str) -> Path:
    p = dirpath / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def test_code_claims_are_faithful_permalinked_and_cover_four_predicates(tmp_path):
    from surfaces.cli.commands.skills import compile_repo_code
    from surfaces.cli.runtime.compiler.extractors.evidence import (
        build_evidence,
        make_evidence_id,
    )
    from surfaces.cli.runtime.connector.connectors.local_code import ingest as ingest_code

    _write(tmp_path, "fixture.py", _FIXTURE_PY)
    _, chunks = ingest_code(tmp_path, "ws", "local/fix")
    ev_map = {make_evidence_id(build_evidence(ch)): ch for ch in chunks}

    _, claims, rels = compile_repo_code(tmp_path, "local/fix")
    assert claims, "expected code claims"

    predicates = set()
    for c in claims:
        predicates.add(c.predicate)
        chunk = ev_map[c.evidence]
        assert c.object in chunk.text, f"{c.predicate} {c.object!r} not verbatim in its chunk"
        url = c.metadata.get("evidence_url", "")
        assert _URL_RE.match(url), f"claim {c.predicate} has bad evidence_url {url!r}"
        assert url == chunk.metadata.get("url"), "evidence_url must equal the chunk permalink"
    assert CODE_PREDICATES <= predicates, f"missing predicates: {CODE_PREDICATES - predicates}"
    assert any(r.type == "inherits" for r in rels), "inherits must also emit a relationship edge"


def test_build_code_seals_a_docs_free_architecture_brain(tmp_path, monkeypatch):
    from surfaces.cli.commands.build import app as build_app
    from surfaces.cli.runtime.brain.artifact import load_artifact

    repo = tmp_path / "repo"
    _write(repo, "fixture.py", _FIXTURE_PY)  # NO markdown at all
    brain = tmp_path / "brain"
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain))
    monkeypatch.setenv("PRAXIS_SKILLS_DIR", str(tmp_path / "skills"))

    result = CliRunner().invoke(build_app, ["--code", str(repo)])
    assert result.exit_code == 0, result.output
    loaded = load_artifact(brain, verify=True)  # the ADR-0003 seal holds
    preds = {c.predicate for c in loaded.claims}
    assert preds & CODE_PREDICATES, f"docs-free build produced no architecture claims: {preds}"


def test_build_merges_code_and_docs_into_one_brain(tmp_path, monkeypatch):
    from surfaces.cli.commands.build import app as build_app
    from surfaces.cli.runtime.brain.artifact import load_artifact

    repo = tmp_path / "repo"
    _write(repo, "fixture.py", _FIXTURE_PY)
    _write(repo, "CONTRIBUTING.md", _FIXTURE_MD)
    brain = tmp_path / "brain"
    monkeypatch.setenv("PRAXIS_BRAIN_DIR", str(brain))
    monkeypatch.setenv("PRAXIS_SKILLS_DIR", str(tmp_path / "skills"))

    result = CliRunner().invoke(build_app, ["--code", str(repo), "--docs", str(repo)])
    assert result.exit_code == 0, result.output
    loaded = load_artifact(brain, verify=True)
    preds = {c.predicate for c in loaded.claims}
    assert preds & CODE_PREDICATES, "expected architecture claims from --code"
    assert preds - CODE_PREDICATES, "expected doc/convention claims from --docs in the same brain"
