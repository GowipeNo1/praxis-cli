"""Tests for all built-in IndexProviders, Contracts, and URI Builders — Sprint 37."""
import pytest
from pathlib import Path

from surfaces.cli.runtime.index.contracts.index_contract import (
    IndexContract, ManifestContract, SymbolContract, canonical_uri, EntityKind, RelationshipKind
)
from surfaces.cli.runtime.index.providers.vector import VectorProvider
from surfaces.cli.runtime.index.providers.keyword import KeywordProvider
from surfaces.cli.runtime.index.providers.symbol import SymbolProvider
from surfaces.cli.runtime.index.providers.metadata import MetadataProvider
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.core.errors import DuplicateSymbolError, IndexBuildError


def make_entity(name: str, kind: str = "Class") -> EntityContract:
    return EntityContract(
        id=f"ent-{name}", name=name, kind=kind, repository="repo",
        document="a.py", chunk="c1", evidence_id="ev1", metadata={}
    )


class TestIndexContracts:
    def test_uri_builder(self):
        uri = canonical_uri("backend", "entity", "Workspace")
        assert uri == "praxis://workspace/backend/entity/Workspace"

    def test_index_contract_roundtrip(self):
        c = IndexContract("id1", "vector", "repo", "ws", "1.0", "1.0", "now", {})
        assert IndexContract.from_dict(c.to_dict()) == c

    def test_symbol_contract_roundtrip(self):
        c = SymbolContract("s1", "name", "Class", "repo", "a.py", "ent-name", "path")
        assert SymbolContract.from_dict(c.to_dict()) == c

    def test_enums(self):
        assert EntityKind.CLASS.value == "CLASS"
        assert RelationshipKind.CONTAINS.value == "CONTAINS"


class TestVectorProvider:
    def test_build_and_search(self, tmp_path):
        p = VectorProvider(tmp_path)
        ent = make_entity("Foo")
        p.build("repo", "ws", [ent], [], [])
        assert p._path("repo").exists()
        res = p.search("repo", "ent-Foo")
        assert len(res) == 1
        assert res[0]["id"] == "ent-Foo"
        p.delete("repo")
        assert not p._path("repo").exists()


class TestKeywordProvider:
    def test_build_and_search(self, tmp_path):
        p = KeywordProvider(tmp_path)
        ent = make_entity("AuthManager")
        p.build("repo", "ws", [ent], [], [])
        res = p.search("repo", "AuthManager")
        assert len(res) == 1
        assert "AuthManager" in res[0]["uri"]


class TestSymbolProvider:
    def test_build_symbols(self, tmp_path):
        p = SymbolProvider(tmp_path)
        ent1 = make_entity("Foo", kind="Class")
        ent2 = make_entity("bar", kind="Function")
        p.build("repo", "ws", [ent1, ent2], [], [])
        res = p.search("repo", "Foo")
        assert len(res) == 1
        assert res[0]["name"] == "Foo"

    def test_duplicate_symbol_raises(self, tmp_path):
        p = SymbolProvider(tmp_path)
        ent1 = make_entity("Foo", kind="Class")
        ent2 = make_entity("Foo", kind="Class") # Same name in same repo/doc
        with pytest.raises(DuplicateSymbolError):
            p.build("repo", "ws", [ent1, ent2], [], [])


class TestMetadataProvider:
    def test_build_metadata(self, tmp_path):
        p = MetadataProvider(tmp_path)
        ent = make_entity("Foo", kind="Class")
        meta = p.build("repo", "ws", [ent], [], [])
        assert meta["entity_kinds"]["Class"] == 1

    def test_build_relationships(self, tmp_path):
        from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
        p = MetadataProvider(tmp_path)
        rel = RelationshipContract("r1", "s", "t", "CALLS", "ev1", {})
        meta = p.build("repo", "ws", [], [], [rel])
        assert meta["relationship_types"]["CALLS"] == 1


class TestProviderErrors:
    def test_vector_provider_errors(self, tmp_path):
        from unittest.mock import patch
        p = VectorProvider(tmp_path)
        ent = make_entity("Foo")
        
        # 1. write error
        with patch("builtins.open", side_effect=IOError("write fail")):
            with pytest.raises(IndexBuildError):
                p.build("repo", "ws", [ent], [], [])

        # 2. search missing and corrupt
        assert p.search("ghost", "query") == []
        p.store_dir.mkdir(parents=True, exist_ok=True)
        (p.store_dir / "bad.json").write_text("bad json", encoding="utf-8")
        assert p.search("bad", "query") == []

        # 3. delete OS error
        p.build("repo", "ws", [ent], [], [])
        with patch("pathlib.Path.unlink", side_effect=OSError("unlink fail")):
            p.delete("repo")  # should not raise
            
    def test_keyword_provider_errors(self, tmp_path):
        from unittest.mock import patch
        from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
        p = KeywordProvider(tmp_path)
        ent = make_entity("Foo")
        claim = ClaimContract("cl1", "Subject", "owns", "Object", 1.0, "ev1", {})

        # 1. build claims & search intersection
        p.build("repo", "ws", [ent], [claim], [])
        assert len(p.search("repo", "Subject owns")) == 1
        assert p.search("repo", "") == []

        # 2. write error
        with patch("builtins.open", side_effect=IOError("write fail")):
            with pytest.raises(IndexBuildError):
                p.build("repo", "ws", [ent], [], [])

        # 3. search corrupt
        (p.store_dir / "bad.json").write_text("bad json", encoding="utf-8")
        assert p.search("bad", "query") == []

        # 4. delete OS error
        p.build("repo", "ws", [ent], [], [])
        with patch("pathlib.Path.unlink", side_effect=OSError("unlink fail")):
            p.delete("repo")  # should not raise

    def test_symbol_provider_errors(self, tmp_path):
        from unittest.mock import patch
        p = SymbolProvider(tmp_path)
        ent = make_entity("Foo", kind="Class")

        # 1. write error
        with patch("builtins.open", side_effect=IOError("write fail")):
            with pytest.raises(IndexBuildError):
                p.build("repo", "ws", [ent], [], [])

        # 2. search missing and corrupt
        assert p.search("ghost", "query") == []
        (p.store_dir / "bad.json").write_text("bad json", encoding="utf-8")
        assert p.search("bad", "query") == []

        # 3. delete OS error
        p.build("repo", "ws", [ent], [], [])
        with patch("pathlib.Path.unlink", side_effect=OSError("unlink fail")):
            p.delete("repo")  # should not raise

    def test_metadata_provider_errors(self, tmp_path):
        from unittest.mock import patch
        p = MetadataProvider(tmp_path)
        ent = make_entity("Foo")

        # 1. write error
        with patch("builtins.open", side_effect=IOError("write fail")):
            with pytest.raises(IndexBuildError):
                p.build("repo", "ws", [ent], [], [])

        # 2. search missing and corrupt
        assert p.search("ghost", "query") == []
        (p.store_dir / "bad.json").write_text("bad json", encoding="utf-8")
        assert p.search("bad", "query") == []

        # 3. delete OS error
        p.build("repo", "ws", [ent], [], [])
        with patch("pathlib.Path.unlink", side_effect=OSError("unlink fail")):
            p.delete("repo")  # should not raise

