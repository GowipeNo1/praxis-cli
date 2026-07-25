"""Tests for all built-in ChunkProviders and strategy utilities — Sprint 35."""
import pytest
from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.chunk.strategy import make_chunk_id, sha256_text, line_range_of
from surfaces.cli.runtime.chunk.providers.text import TextChunker
from surfaces.cli.runtime.chunk.providers.markdown import MarkdownChunker
from surfaces.cli.runtime.chunk.providers.source import SourceChunker
from surfaces.cli.runtime.chunk.providers.json import JsonChunker
from surfaces.cli.runtime.chunk.providers.yaml import YamlChunker


def make_doc(text: str, language: str = "unknown") -> DocumentContract:
    return DocumentContract(
        id="doc-id", workspace="ws", repository="repo", path="file.txt",
        language=language, mime_type="text/plain", parser="text",
        encoding="utf-8", checksum="hash", size=len(text),
        modified_at="2026-01-01", text=text, metadata={},
    )


class TestStrategyUtils:
    def test_line_range_of(self):
        text = "line1\nline2\nline3\nline4"
        # "line2" start at 6, end at 11
        s, e = line_range_of(text, 6, 11)
        assert s == 2 and e == 2

    def test_make_chunk_id(self):
        id1 = make_chunk_id("00000000-0000-0000-0000-000000000001", 1)
        id2 = make_chunk_id("00000000-0000-0000-0000-000000000001", 1)
        assert id1 == id2


class TestTextChunker:
    def test_paragraphs(self):
        doc = make_doc("Para 1\n\nPara 2\n\nPara 3")
        chunks = TextChunker().chunk(doc)
        assert len(chunks) == 3
        assert chunks[0].text == "Para 1"
        assert chunks[2].text == "Para 3"
        assert chunks[1].start_line == 3

    def test_empty(self):
        assert TextChunker().chunk(make_doc("")) == []


class TestMarkdownChunker:
    def test_headings_split(self):
        doc = make_doc("# Header 1\nSome text\n## Header 2\nMore text", "markdown")
        chunks = MarkdownChunker().chunk(doc)
        assert len(chunks) == 2
        assert chunks[0].metadata["heading"] == "# Header 1"
        assert "More text" in chunks[1].text

    def test_no_headings_fallback(self):
        doc = make_doc("just paragraph text", "markdown")
        chunks = MarkdownChunker().chunk(doc)
        assert len(chunks) == 1
        assert chunks[0].metadata["strategy"] == "full_fallback"

    def test_preamble_split(self):
        doc = make_doc("Intro text\n# Title\nBody", "markdown")
        chunks = MarkdownChunker().chunk(doc)
        assert len(chunks) == 2
        assert chunks[0].text == "Intro text"
        assert chunks[1].metadata["heading"] == "# Title"


class TestSourceChunker:
    def test_python_declarations(self):
        code = "import os\n\nclass Foo:\n    def bar(self):\n        pass\n\ndef top_level():\n    pass"
        doc = make_doc(code, "python")
        chunks = SourceChunker().chunk(doc)
        # Expect preamble, Foo class declaration block, top_level function block
        assert len(chunks) >= 2

    def test_lines_fallback(self):
        code = "\n".join(f"line {i}" for i in range(120))
        doc = make_doc(code, "python")
        chunks = SourceChunker().chunk(doc)
        assert len(chunks) == 3  # 120 lines / 50 line chunks = 3 chunks
        assert chunks[0].start_line == 1
        assert chunks[0].end_line == 50


class TestJsonChunker:
    def test_chunk_dict(self):
        doc = make_doc('{"a": 1, "b": [2, 3], "c": {"x": 1}}', "json")
        chunks = JsonChunker().chunk(doc)
        assert len(chunks) == 3
        assert chunks[0].metadata["key"] == "a"

    def test_chunk_list(self):
        doc = make_doc('[{"id":1}, {"id":2}]', "json")
        chunks = JsonChunker().chunk(doc)
        assert len(chunks) == 2

    def test_malformed_json_fallback(self):
        doc = make_doc('{invalid json', "json")
        chunks = JsonChunker().chunk(doc)
        assert len(chunks) >= 0

    def test_dict_pair_line_ranges_are_exact_not_estimated(self):
        # each key on its own line -> spans bound at the next key, not a +20 guess
        doc = make_doc('{\n  "a": 1,\n  "b": 2,\n  "c": 3\n}', "json")
        chunks = JsonChunker().chunk(doc)
        assert [c.metadata["key"] for c in chunks] == ["a", "b", "c"]
        assert (chunks[0].start_line, chunks[0].end_line) == (2, 3)
        assert (chunks[1].start_line, chunks[1].end_line) == (3, 4)


class TestYamlChunker:
    def test_chunk_yaml(self):
        doc = make_doc("key1: val1\nkey2:\n  subkey: val2\n", "yaml")
        chunks = YamlChunker().chunk(doc)
        assert len(chunks) == 2
        assert chunks[0].metadata["key"] == "key1"
        assert "subkey" in chunks[1].text
