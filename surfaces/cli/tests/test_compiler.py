"""Tests for CompilerProviders and extractor utilities — Sprint 36."""
import pytest

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.compiler.extractors.evidence import (
    build_evidence, make_evidence_id, make_entity_id, make_claim_id, make_relationship_id,
)
from surfaces.cli.runtime.compiler.providers.text import TextCompiler
from surfaces.cli.runtime.compiler.providers.markdown import MarkdownCompiler
from surfaces.cli.runtime.compiler.providers.source import SourceCompiler
from surfaces.cli.runtime.compiler.providers.json import JsonCompiler
from surfaces.cli.runtime.compiler.providers.yaml import YamlCompiler


def make_chunk(meta: dict, path: str = "src/main.py", lang: str = "python") -> ChunkContract:
    return ChunkContract(
        id="c1", document_id="d1", workspace="ws", repository="repo",
        path=path, language=lang, index=0, start_line=1, end_line=10,
        checksum="hash", text="test chunk", metadata=meta,
    )


class TestExtractorUtils:
    def test_make_ids_deterministic(self):
        id1 = make_entity_id("ws", "repo", "a.py", "Foo")
        id2 = make_entity_id("ws", "repo", "a.py", "Foo")
        assert id1 == id2

    def test_make_relationship_id(self):
        id1 = make_relationship_id("src", "dst", "calls")
        id2 = make_relationship_id("src", "dst", "calls")
        assert id1 == id2


class TestTextCompiler:
    def test_compile_chunk(self):
        chunk = make_chunk({}, lang="unknown")
        ents, claims, rels = TextCompiler().compile_chunk(chunk, "ws")
        assert len(ents) == 1
        assert ents[0].kind == "Config"
        assert len(claims) == 1
        assert claims[0].predicate == "contains"


class TestMarkdownCompiler:
    def test_compile_chunk_section(self):
        chunk = make_chunk({"heading": "## Overview"}, lang="markdown")
        ents, claims, _ = MarkdownCompiler().compile_chunk(chunk, "ws")
        assert len(ents) == 1
        assert ents[0].kind == "Section"
        assert ents[0].name == "## Overview"

    def test_compile_chunk_policy(self):
        chunk = make_chunk({"heading": "## Security Policy"}, lang="markdown")
        ents, _, _ = MarkdownCompiler().compile_chunk(chunk, "ws")
        assert ents[0].kind == "Policy"

    def test_verbatim_heading_claim_is_not_structural(self):
        chunk = ChunkContract(
            id="c1", document_id="d1", workspace="ws", repository="repo",
            path="d.md", language="markdown", index=0, start_line=1, end_line=3,
            checksum="h", text="## Overview\nbody", metadata={"heading": "## Overview"},
        )
        _, claims, _ = MarkdownCompiler().compile_chunk(chunk, "ws")
        assert claims[0].metadata == {}  # object is verbatim in the chunk

    def test_synthesized_heading_claim_is_structural(self):
        # heading-less chunk -> synthesized "Document Preamble" label, not in text
        chunk = make_chunk({}, path="d.md", lang="markdown")  # text="test chunk"
        _, claims, _ = MarkdownCompiler().compile_chunk(chunk, "ws")
        assert claims[0].object == "Document Preamble"
        assert claims[0].metadata == {"structural": True}


class TestSourceCompiler:
    def test_compile_chunk_class(self):
        chunk = make_chunk({"declaration": "class Foo:"}, lang="python")
        ents, claims, rels = SourceCompiler().compile_chunk(chunk, "ws")
        assert len(ents) == 1
        assert ents[0].kind == "Class"
        assert ents[0].name == "Foo"

    def test_compile_chunk_function(self):
        chunk = make_chunk({"declaration": "def get_user():"}, lang="python")
        ents, _, _ = SourceCompiler().compile_chunk(chunk, "ws")
        assert ents[0].kind == "Function"

    def test_compile_chunk_fallback(self):
        chunk = make_chunk({}, lang="python")  # no declaration meta
        ents, _, _ = SourceCompiler().compile_chunk(chunk, "ws")
        assert len(ents) == 1
        assert ents[0].kind == "Function"
        assert ents[0].name.startswith("CodeBlock_")


class TestJsonCompiler:
    def test_compile_chunk_key(self):
        chunk = make_chunk({"key": "database"}, lang="json")
        ents, claims, _ = JsonCompiler().compile_chunk(chunk, "ws")
        assert len(ents) == 1
        assert ents[0].kind == "Config"
        assert ents[0].name == "Key_database"

    def test_compile_chunk_index(self):
        chunk = make_chunk({"index": 5}, lang="json")
        ents, _, _ = JsonCompiler().compile_chunk(chunk, "ws")
        assert len(ents) == 1
        assert ents[0].name == "Item_5"


class TestYamlCompiler:
    def test_compile_chunk(self):
        chunk = make_chunk({"key": "server"}, lang="yaml")
        ents, claims, _ = YamlCompiler().compile_chunk(chunk, "ws")
        assert len(ents) == 1
        assert ents[0].name == "Key_server"
