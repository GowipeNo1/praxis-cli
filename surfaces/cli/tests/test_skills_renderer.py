"""Tests for the skills renderer (Sprint 49-B)."""
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.skills.renderer import render_decisions, render_skills


def _entity(name, kind, repo="backend", doc="a.py"):
    return EntityContract(id=f"e-{name}", name=name, kind=kind, repository=repo,
                           document=doc, chunk="c1", evidence_id="ev1", metadata={})


def _history_claim(subject, predicate, obj="x"):
    return ClaimContract(
        id=f"c-{subject}-{predicate}", subject=subject, predicate=predicate, object=obj,
        confidence=0.7, evidence="ev1",
        metadata={"human_readable": f"{subject} {predicate} {obj}", "source": "git-history"},
    )


class TestRenderSkills:
    def test_returns_four_files_including_index(self):
        sections = render_skills([], [], [])
        assert set(sections.keys()) == {
            "SKILLS.md", "architecture-overview.md", "module-ownership.md", "key-decisions.md",
        }

    def test_index_links_all_sections(self):
        sections = render_skills([], [], [])
        index = sections["SKILLS.md"]
        for name in sections:
            if name != "SKILLS.md":
                assert f"({name})" in index

    def test_architecture_overview_counts_entities(self):
        entities = [_entity("A", "Class"), _entity("B", "Class"), _entity("C", "Policy")]
        sections = render_skills(entities, [], [])
        overview = sections["architecture-overview.md"]
        assert "backend" in overview
        assert "Class: 2" in overview
        assert "Policy: 1" in overview

    def test_empty_architecture_shows_placeholder(self):
        sections = render_skills([], [], [])
        assert "No entities compiled" in sections["architecture-overview.md"]

    def test_module_ownership_groups_by_file(self):
        claims = [
            _history_claim("auth.py", "is_change_hotspot", "6 commits"),
            _history_claim("auth.py", "is_frequently_fixed", "3 fix commits"),
            _history_claim("db.py", "primarily_owned_by", "Alice"),
        ]
        sections = render_skills([], claims, [])
        ownership = sections["module-ownership.md"]
        assert "`auth.py`" in ownership
        assert "`db.py`" in ownership
        assert "hotspot" in ownership.lower() or "is_change_hotspot" in ownership

    def test_module_ownership_ignores_non_history_claims(self):
        claims = [ClaimContract(id="c1", subject="a.py", predicate="contains", object="Foo",
                                 confidence=1.0, evidence="ev1", metadata={})]
        sections = render_skills([], claims, [])
        assert "No git-history claims" in sections["module-ownership.md"]

    def test_key_decisions_lists_policy_entities(self):
        entities = [_entity("Use SQLite ADR", "Policy", doc="docs/adr-003.md"), _entity("Foo", "Class")]
        sections = render_skills(entities, [], [])
        decisions = sections["key-decisions.md"]
        assert "Use SQLite ADR" in decisions
        assert "docs/adr-003.md" in decisions
        assert "Foo" not in decisions  # non-Policy entity excluded

    def test_deterministic_output(self):
        entities = [_entity("B", "Class"), _entity("A", "Class")]
        claims = [_history_claim("z.py", "is_change_hotspot"), _history_claim("a.py", "is_change_hotspot")]
        s1 = render_skills(entities, claims, [])
        s2 = render_skills(list(reversed(entities)), list(reversed(claims)), [])
        assert s1 == s2


class TestRenderDecisions:
    def test_one_file_per_policy(self):
        entities = [_entity("Use SQLite", "Policy", doc="adr.md"), _entity("Foo", "Class")]
        out = render_decisions(entities)
        assert len(out) == 1
        assert "use-sqlite.md" in out

    def test_slug_is_filesystem_safe(self):
        entities = [_entity("Use SQLite: Over Postgres!", "Policy")]
        out = render_decisions(entities)
        assert list(out.keys()) == ["use-sqlite-over-postgres.md"]

    def test_no_policies_returns_empty(self):
        assert render_decisions([_entity("Foo", "Class")]) == {}
