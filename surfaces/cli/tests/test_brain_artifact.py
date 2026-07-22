"""Tests for the deterministic brain artifact writer/loader (Sprint 49-B)."""
import pytest

from surfaces.cli.core.errors import BrainError
from surfaces.cli.runtime.brain.artifact import load_artifact, write_artifact
from surfaces.cli.runtime.contracts.brain_manifest_contract import RepositorySource
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract


def _entity(i):
    return EntityContract(
        id=f"ent-{i}", name=f"Entity{i}", kind="Class",
        repository="backend", document="a.py", chunk="c1",
        evidence_id="ev1", metadata={},
    )


def _claim(i):
    return ClaimContract(
        id=f"claim-{i}", subject=f"s{i}", predicate="contains", object=f"o{i}",
        confidence=0.9, evidence="ev1", metadata={"human_readable": f"claim {i}"},
    )


def _rel(i):
    return RelationshipContract(
        id=f"rel-{i}", source=f"ent-{i}", target=f"ent-{i+1}", type="contains",
        evidence_id="ev1", metadata={},
    )


def _write(brain_dir, n=3, skills=None, decisions=None):
    return write_artifact(
        brain_dir,
        workspace_id="ws1",
        workspace_name="Workspace One",
        repositories=[RepositorySource(id="backend", source_commit="abc123")],
        entities=[_entity(i) for i in range(n)],
        claims=[_claim(i) for i in range(n)],
        relationships=[_rel(i) for i in range(n)],
        skills=skills or {"SKILLS.md": "# Skills\n"},
        decisions=decisions or {},
    )


class TestWriteArtifact:
    def test_writes_expected_files(self, tmp_path):
        brain_dir = tmp_path / "brain"
        _write(brain_dir)
        assert (brain_dir / "manifest.json").exists()
        assert (brain_dir / "claims" / "claims.jsonl").exists()
        assert (brain_dir / "graph" / "nodes.jsonl").exists()
        assert (brain_dir / "graph" / "edges.jsonl").exists()
        assert (brain_dir / "skills" / "SKILLS.md").exists()

    def test_manifest_counts_match(self, tmp_path):
        manifest = _write(tmp_path / "brain", n=5)
        assert manifest.knowledge_nodes == 5
        assert manifest.claims == 5

    def test_no_enriched_file_when_absent(self, tmp_path):
        brain_dir = tmp_path / "brain"
        _write(brain_dir)
        assert not (brain_dir / "claims" / "enriched.jsonl").exists()

    def test_stale_files_removed_on_rebuild(self, tmp_path):
        brain_dir = tmp_path / "brain"
        _write(brain_dir, skills={"SKILLS.md": "x", "old-skill.md": "stale"})
        assert (brain_dir / "skills" / "old-skill.md").exists()
        _write(brain_dir, skills={"SKILLS.md": "x"})  # rebuild without old-skill
        assert not (brain_dir / "skills" / "old-skill.md").exists()


class TestDeterminism:
    def test_same_input_same_hash(self, tmp_path):
        m1 = _write(tmp_path / "b1")
        m2 = _write(tmp_path / "b2")
        assert m1.brain_hash == m2.brain_hash

    def test_different_input_different_hash(self, tmp_path):
        m1 = _write(tmp_path / "b1", n=3)
        m2 = _write(tmp_path / "b2", n=4)
        assert m1.brain_hash != m2.brain_hash

    def test_hash_independent_of_input_order(self, tmp_path):
        brain_dir1 = tmp_path / "b1"
        write_artifact(
            brain_dir1, workspace_id="ws", workspace_name="W",
            repositories=[], entities=[_entity(0), _entity(1)],
            claims=[_claim(0), _claim(1)], relationships=[],
            skills={"SKILLS.md": "x"}, decisions={},
        )
        brain_dir2 = tmp_path / "b2"
        write_artifact(
            brain_dir2, workspace_id="ws", workspace_name="W",
            repositories=[], entities=[_entity(1), _entity(0)],  # reversed
            claims=[_claim(1), _claim(0)], relationships=[],
            skills={"SKILLS.md": "x"}, decisions={},
        )
        assert load_artifact(brain_dir1).manifest.brain_hash == \
               load_artifact(brain_dir2).manifest.brain_hash


class TestLoadAndVerify:
    def test_round_trip(self, tmp_path):
        brain_dir = tmp_path / "brain"
        _write(brain_dir, n=3)
        brain = load_artifact(brain_dir)
        assert len(brain.entities) == 3
        assert len(brain.claims) == 3
        assert len(brain.relationships) == 3

    def test_missing_artifact_raises(self, tmp_path):
        with pytest.raises(BrainError, match="No brain artifact"):
            load_artifact(tmp_path / "nowhere")

    def test_tampered_claims_file_fails_verification(self, tmp_path):
        brain_dir = tmp_path / "brain"
        _write(brain_dir)
        claims_file = brain_dir / "claims" / "claims.jsonl"
        # Valid JSONL, but different bytes than what was hashed — the tamper
        # a real attacker (or bit-rot) would produce, not a parse error.
        tampered = claims_file.read_text(encoding="utf-8").replace('"confidence":0.9', '"confidence":0.1')
        claims_file.write_text(tampered, encoding="utf-8")
        with pytest.raises(BrainError, match="integrity check"):
            load_artifact(brain_dir, verify=True)

    def test_verify_false_skips_check(self, tmp_path):
        brain_dir = tmp_path / "brain"
        _write(brain_dir)
        claims_file = brain_dir / "claims" / "claims.jsonl"
        tampered = claims_file.read_text(encoding="utf-8").replace('"confidence":0.9', '"confidence":0.1')
        claims_file.write_text(tampered, encoding="utf-8")
        brain = load_artifact(brain_dir, verify=False)  # should not raise
        assert brain is not None
