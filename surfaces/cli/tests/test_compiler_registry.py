"""Tests for ChunkCompilerRegistry — Sprint 36."""
import pytest

from surfaces.cli.runtime.compiler.registry import ChunkCompilerRegistry, build_default_registry
from surfaces.cli.runtime.compiler.providers.text import TextCompiler
from surfaces.cli.runtime.compiler.providers.markdown import MarkdownCompiler
from surfaces.cli.core.errors import CompilerNotFoundError


class TestChunkCompilerRegistry:
    def test_register_and_resolve(self):
        r = ChunkCompilerRegistry()
        r.register(MarkdownCompiler())
        assert r.resolve("markdown").compiler_name == "markdown"

    def test_register_duplicate_raises(self):
        r = ChunkCompilerRegistry()
        r.register(MarkdownCompiler())
        class FakeCompiler:
            compiler_name = "fake"
            supported_languages = frozenset({"markdown"})
            def supports(self, l): return True
            def compile_chunk(self, c, w): return [], [], []
        with pytest.raises(ValueError, match="already registered"):
            r.register(FakeCompiler())

    def test_resolve_default(self):
        r = ChunkCompilerRegistry()
        r.register(TextCompiler(), default=True)
        assert r.resolve("cobol").compiler_name == "text"

    def test_resolve_missing_raises(self):
        r = ChunkCompilerRegistry()
        with pytest.raises(CompilerNotFoundError):
            r.resolve("unknown")
            
    def test_list(self):
        r = ChunkCompilerRegistry()
        r.register(MarkdownCompiler())
        assert "markdown" in r.list()
