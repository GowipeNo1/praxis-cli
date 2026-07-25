"""S-R5 — stop mangling evidence.

The certified SKILL.md is the deliverable a named human signs. Before this
sprint the docs path produced truncated sentence fragments (hard-wrapped lines
split into pieces), doubled bullets (a leading `- ` re-prefixed by the
renderer), docs entities all named after the repo slug (so `graph <topic>`
dead-ended), and inherits edges whose target was a bare base-class name (so
`graph` printed "(no relationships)" on real base classes).

Each test here is a regression guard for one of those. Faithfulness (ADR-0001)
must survive every fix: a claim's object stays a verbatim substring of its
evidence chunk, and the permalink line range still spans the quoted words.
"""
from __future__ import annotations

from pathlib import Path

from surfaces.cli.runtime.compiler.extractors.evidence import (
    build_evidence,
    make_evidence_id,
)
from surfaces.cli.runtime.connector.connectors.local_docs import ingest as ingest_docs


def _write(dirpath: Path, name: str, content: str) -> Path:
    p = dirpath / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def _docs_claims_and_chunks(repo: Path):
    from surfaces.cli.commands.skills import compile_repo_docs

    _, chunks = ingest_docs(repo, "ws", "local/fix")
    ev_map = {make_evidence_id(build_evidence(ch)): ch for ch in chunks}
    _, claims = compile_repo_docs(repo, "local/fix")
    return claims, ev_map


# A hard-wrapped normative sentence — the norm in real CONTRIBUTING files.
_WRAPPED_MD = (
    "# Contributing\n"
    "\n"
    "Every pull request must be reviewed by a second engineer before it is\n"
    "merged into the main branch.\n"
)


def test_hard_wrapped_sentence_becomes_one_span_not_fragments(tmp_path):
    _write(tmp_path, "CONTRIBUTING.md", _WRAPPED_MD)
    claims, ev_map = _docs_claims_and_chunks(tmp_path)
    assert claims, "expected a claim from the wrapped rule"
    # The whole sentence survives — not a mid-wrap fragment like "merged into the
    # main branch." on its own, nor a truncation that drops the tail.
    joined = " ".join(c.object for c in claims)
    assert "must be reviewed by a second engineer before it is merged" in joined, (
        f"wrapped sentence was fragmented: {[c.object for c in claims]}"
    )
    for c in claims:  # faithfulness holds after unwrapping
        assert c.object in ev_map[c.evidence].text, f"{c.object!r} not verbatim in chunk"


_BULLET_MD = (
    "# Rules\n"
    "\n"
    "- Never commit secrets directly to the main branch.\n"
    "- Always run the test suite before pushing.\n"
)


def test_bulleted_rule_has_no_leading_marker(tmp_path):
    _write(tmp_path, "RULES.md", _BULLET_MD)
    claims, ev_map = _docs_claims_and_chunks(tmp_path)
    assert claims, "expected claims from the bulleted rules"
    for c in claims:
        assert not c.object.lstrip().startswith(("- ", "* ", "+ ")), (
            f"claim object keeps a leading bullet marker: {c.object!r}"
        )
        assert c.object in ev_map[c.evidence].text, f"{c.object!r} not verbatim in chunk"


def test_rendered_skill_has_no_doubled_bullets(tmp_path):
    from surfaces.cli.runtime.skills.skill_distiller import distill, render_skill

    _write(tmp_path, "RULES.md", _BULLET_MD)
    claims, _ = _docs_claims_and_chunks(tmp_path)
    drafts = distill(claims)
    assert drafts, "expected at least one drafted skill"
    md = "\n".join(render_skill(d) for d in drafts)
    assert "- - " not in md and "-  - " not in md, f"doubled bullet in rendered skill:\n{md}"


def test_docs_entity_named_after_file_not_repo_slug(tmp_path):
    from surfaces.cli.commands.skills import compile_repo_docs

    _write(tmp_path, "CONTRIBUTING.md", _WRAPPED_MD)
    entities, _ = compile_repo_docs(tmp_path, "local/fix")
    assert entities, "expected a docs entity"
    names = {e.name for e in entities}
    assert "local/fix" not in names, "docs entity is still named after the repo slug"
    assert any("CONTRIBUTING.md" in n for n in names), (
        f"docs entity should be named after its file, got {names}"
    )


_INHERIT_PY = (
    "class Base:\n"
    "    x = 1\n"
    "\n"
    "\n"
    "class Sub(Base):\n"
    "    y = 2\n"
)


def test_inherits_edge_target_resolves_to_a_real_entity(tmp_path):
    from surfaces.cli.commands.skills import compile_repo_code

    _write(tmp_path, "models.py", _INHERIT_PY)
    entities, _, rels = compile_repo_code(tmp_path, "local/fix")
    by_id = {e.id: e for e in entities}
    inh = [r for r in rels if r.type == "inherits"]
    assert inh, "expected an inherits relationship"
    resolved = [r for r in inh if r.target in by_id]
    assert resolved, (
        "no inherits edge resolves to a known entity id — graph will show "
        f"'(no relationships)' on the base class. targets={[r.target for r in inh]}"
    )
    # The resolved edge points at the Base entity, so graph collects it as an
    # inbound edge on Base (finding 29).
    assert any(by_id[r.target].name == "Base" for r in resolved)
