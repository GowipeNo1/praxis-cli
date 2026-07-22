"""Tests for ParserRegistry — Sprint 34."""
import pytest

from surfaces.cli.runtime.parser.registry import ParserRegistry, build_default_registry
from surfaces.cli.runtime.parser.parsers.text_parser import TextParser
from surfaces.cli.runtime.parser.parsers.source_parser import SourceParser
from surfaces.cli.runtime.parser.parsers.markdown_parser import MarkdownParser
from surfaces.cli.runtime.parser.parsers.json_parser import JsonParser
from surfaces.cli.runtime.parser.parsers.yaml_parser import YamlParser
from surfaces.cli.runtime.parser.parsers.toml_parser import TomlParser
from surfaces.cli.core.errors import ParserNotFoundError


class TestParserRegistry:
    def test_register_and_resolve(self):
        r = ParserRegistry()
        r.register(SourceParser())
        p = r.resolve("python")
        assert p.parser_name == "source"

    def test_resolve_fallback_to_default(self):
        r = ParserRegistry()
        r.register(TextParser(), default=True)
        p = r.resolve("cobol")
        assert p.parser_name == "text"

    def test_resolve_no_match_no_default_raises(self):
        r = ParserRegistry()
        r.register(SourceParser())
        with pytest.raises(ParserNotFoundError):
            r.resolve("cobol")

    def test_resolve_exact_wins_over_default(self):
        r = ParserRegistry()
        r.register(TextParser(), default=True)
        r.register(MarkdownParser())
        assert r.resolve("markdown").parser_name == "markdown"
        assert r.resolve("unknown").parser_name == "text"

    def test_list_returns_sorted_languages(self):
        r = ParserRegistry()
        r.register(SourceParser())
        r.register(MarkdownParser())
        langs = r.list()
        assert langs == sorted(langs)

    def test_list_excludes_default_if_not_registered_for_lang(self):
        r = ParserRegistry()
        r.register(TextParser(), default=True)
        # TextParser only covers "unknown"
        assert "unknown" in r.list()

    def test_default_returns_none_when_not_set(self):
        r = ParserRegistry()
        assert r.default() is None

    def test_default_returns_parser_when_set(self):
        r = ParserRegistry()
        r.register(TextParser(), default=True)
        assert r.default().parser_name == "text"

    def test_duplicate_same_parser_ok(self):
        r = ParserRegistry()
        sp = SourceParser()
        r.register(sp)
        r.register(sp)  # Same instance — should not raise

    def test_duplicate_different_parser_raises(self):
        r = ParserRegistry()
        r.register(SourceParser())
        # Create a fake parser that claims "python"
        class FakeParser:
            parser_name = "fake"
            supported_languages = frozenset({"python"})
            def supports(self, l): return l in self.supported_languages
            def parse(self, *a, **kw): pass
        with pytest.raises(ValueError, match="already registered"):
            r.register(FakeParser())

    def test_multiple_languages_per_parser(self):
        r = ParserRegistry()
        r.register(SourceParser())
        for lang in ("python", "typescript", "go", "rust"):
            assert r.resolve(lang).parser_name == "source"

    def test_replace_default(self):
        r = ParserRegistry()
        r.register(TextParser(), default=True)
        r.register(JsonParser(), default=True)
        assert r.default().parser_name == "json"

    def test_empty_registry_list(self):
        assert ParserRegistry().list() == []

    def test_resolve_yaml(self):
        r = ParserRegistry()
        r.register(YamlParser())
        assert r.resolve("yaml").parser_name == "yaml"

    def test_resolve_toml(self):
        r = ParserRegistry()
        r.register(TomlParser())
        assert r.resolve("toml").parser_name == "toml"

    def test_resolve_json(self):
        r = ParserRegistry()
        r.register(JsonParser())
        assert r.resolve("json").parser_name == "json"

    def test_resolve_markdown(self):
        r = ParserRegistry()
        r.register(MarkdownParser())
        assert r.resolve("markdown").parser_name == "markdown"


class TestBuildDefaultRegistry:
    def test_all_parsers_registered(self):
        r = build_default_registry()
        for lang in ("python", "typescript", "markdown", "json", "yaml", "toml", "sql", "unknown"):
            p = r.resolve(lang)
            assert p is not None

    def test_default_is_text_parser(self):
        r = build_default_registry()
        assert r.default().parser_name == "text"

    def test_unknown_falls_back_to_text(self):
        r = build_default_registry()
        assert r.resolve("cobol").parser_name == "text"
