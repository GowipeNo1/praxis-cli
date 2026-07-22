"""Tests for ChunkRegistry — Sprint 35."""
import pytest

from surfaces.cli.runtime.chunk.registry import ChunkRegistry, build_default_registry
from surfaces.cli.runtime.chunk.providers.text import TextChunker
from surfaces.cli.runtime.chunk.providers.markdown import MarkdownChunker
from surfaces.cli.core.errors import ChunkerNotFoundError


class TestChunkRegistry:
    def test_register_and_resolve(self):
        r = ChunkRegistry()
        r.register(MarkdownChunker())
        assert r.resolve("markdown").chunker_name == "markdown"

    def test_register_duplicate_raises(self):
        r = ChunkRegistry()
        r.register(MarkdownChunker())
        class FakeChunker:
            chunker_name = "fake"
            supported_languages = frozenset({"markdown"})
            def supports(self, l): return l in self.supported_languages
            def chunk(self, d): return []
        with pytest.raises(ValueError, match="already registered"):
            r.register(FakeChunker())


    def test_resolve_default(self):
        r = ChunkRegistry()
        r.register(TextChunker(), default=True)
        assert r.resolve("cobol").chunker_name == "text"

    def test_resolve_missing_raises(self):
        r = ChunkRegistry()
        with pytest.raises(ChunkerNotFoundError):
            r.resolve("unknown")
            
    def test_list(self):
        r = ChunkRegistry()
        r.register(MarkdownChunker())
        assert "markdown" in r.list()
