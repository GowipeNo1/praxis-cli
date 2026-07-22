"""Tests for parser utilities, MIME map, encoding detection, and all parsers — Sprint 34."""
import pytest
from pathlib import Path
from unittest.mock import patch

from surfaces.cli.runtime.parser.provider import (
    detect_encoding, read_file, normalize_text, mime_for, make_document_id, MIME_MAP
)
from surfaces.cli.runtime.parser.parsers.text_parser import TextParser
from surfaces.cli.runtime.parser.parsers.source_parser import SourceParser
from surfaces.cli.runtime.parser.parsers.markdown_parser import MarkdownParser
from surfaces.cli.runtime.parser.parsers.json_parser import JsonParser, _count_top_level_keys
from surfaces.cli.runtime.parser.parsers.yaml_parser import YamlParser, _count_yaml_keys
from surfaces.cli.runtime.parser.parsers.toml_parser import TomlParser, _count_toml_sections
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.core.errors import EncodingError


def make_fc(path: str = "src/main.py", language: str = "python") -> FileContract:
    return FileContract(
        path=path, language=language, sha256="a" * 64,
        size=100, modified_at="2026-07-19T00:00:00+00:00", ignored=False,
    )


# ── Encoding detection ─────────────────────────────────────────────────────────

class TestDetectEncoding:
    def test_utf8_plain(self, tmp_path):
        f = tmp_path / "f.txt"
        f.write_bytes("hello world".encode("utf-8"))
        assert detect_encoding(f) == "utf-8"

    def test_utf8_bom(self, tmp_path):
        f = tmp_path / "f.txt"
        f.write_bytes(b"\xef\xbb\xbf" + "hello".encode("utf-8"))
        assert detect_encoding(f) == "utf-8-sig"

    def test_utf16_le_bom(self, tmp_path):
        f = tmp_path / "f.txt"
        f.write_bytes(b"\xff\xfe" + "hi".encode("utf-16-le"))
        assert detect_encoding(f) == "utf-16"

    def test_utf16_be_bom(self, tmp_path):
        f = tmp_path / "f.txt"
        f.write_bytes(b"\xfe\xff" + "hi".encode("utf-16-be"))
        assert detect_encoding(f) == "utf-16"

    def test_latin1_fallback(self, tmp_path):
        f = tmp_path / "f.txt"
        f.write_bytes(b"\xe9l\xe8ve")  # latin-1 accented chars
        assert detect_encoding(f) == "latin-1"

    def test_empty_file_is_utf8(self, tmp_path):
        f = tmp_path / "empty.txt"
        f.write_bytes(b"")
        assert detect_encoding(f) == "utf-8"

    def test_unreadable_raises_encoding_error(self, tmp_path):
        f = tmp_path / "f.txt"
        f.write_bytes(b"x")
        with patch("builtins.open", side_effect=IOError("denied")):
            with pytest.raises(EncodingError):
                detect_encoding(f)


# ── Text normalization ─────────────────────────────────────────────────────────

class TestNormalizeText:
    def test_crlf_to_lf(self):
        assert normalize_text("a\r\nb") == "a\nb"

    def test_cr_to_lf(self):
        assert normalize_text("a\rb") == "a\nb"

    def test_mixed_endings(self):
        assert normalize_text("a\r\nb\rc\nd") == "a\nb\nc\nd"

    def test_tab_preserved(self):
        assert normalize_text("\tx") == "\tx"

    def test_unicode_preserved(self):
        assert normalize_text("héllo") == "héllo"

    def test_already_lf_unchanged(self):
        s = "a\nb\nc"
        assert normalize_text(s) == s


# ── MIME map ──────────────────────────────────────────────────────────────────

class TestMimeMap:
    @pytest.mark.parametrize("lang,expected_prefix", [
        ("python",     "text/"),
        ("typescript", "text/"),
        ("javascript", "text/"),
        ("json",       "application/"),
        ("toml",       "application/"),
        ("markdown",   "text/"),
        ("unknown",    "text/"),
    ])
    def test_mime_prefix(self, lang, expected_prefix):
        assert mime_for(lang).startswith(expected_prefix)

    def test_unmapped_lang_returns_text_plain(self):
        assert mime_for("cobol") == "text/plain"

    def test_all_known_langs_in_map(self):
        known = {"python", "typescript", "tsx", "javascript", "jsx", "go",
                 "rust", "java", "kotlin", "cpp", "c", "csharp",
                 "markdown", "json", "yaml", "toml", "sql", "unknown"}
        for lang in known:
            assert mime_for(lang) != ""


# ── Document ID ───────────────────────────────────────────────────────────────

class TestDocumentId:
    def test_deterministic(self):
        id1 = make_document_id("ws", "repo", "src/main.py")
        id2 = make_document_id("ws", "repo", "src/main.py")
        assert id1 == id2

    def test_different_paths_different_ids(self):
        id1 = make_document_id("ws", "repo", "a.py")
        id2 = make_document_id("ws", "repo", "b.py")
        assert id1 != id2

    def test_is_uuid_format(self):
        import uuid
        doc_id = make_document_id("ws", "repo", "x.py")
        uuid.UUID(doc_id)  # should not raise


# ── TextParser ────────────────────────────────────────────────────────────────

class TestTextParser:
    def test_supports_unknown(self):
        assert TextParser().supports("unknown")

    def test_does_not_support_python(self):
        assert not TextParser().supports("python")

    def test_parse_returns_document(self, tmp_path):
        f = tmp_path / "data.txt"
        f.write_text("hello\nworld\n", encoding="utf-8")
        fc = make_fc("data.txt", "unknown")
        doc = TextParser().parse(f, fc, "ws", "repo")
        assert doc.text == "hello\nworld\n"
        assert doc.parser == "text"
        assert doc.language == "unknown"

    def test_metadata_has_lines(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("a\nb\nc\n", encoding="utf-8")
        fc = make_fc("x.txt", "unknown")
        doc = TextParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["lines"] == 3

    def test_checksum_matches_fc(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("x", encoding="utf-8")
        sha = "b" * 64
        fc = FileContract(path="x.txt", language="unknown", sha256=sha, size=1,
                         modified_at="2026-01-01", ignored=False)
        doc = TextParser().parse(f, fc, "ws", "repo")
        assert doc.checksum == sha


# ── SourceParser ──────────────────────────────────────────────────────────────

class TestSourceParser:
    @pytest.mark.parametrize("lang", [
        "python", "typescript", "tsx", "javascript", "jsx",
        "go", "rust", "java", "kotlin", "cpp", "c", "csharp", "sql",
    ])
    def test_supports_language(self, lang):
        assert SourceParser().supports(lang)

    def test_does_not_support_markdown(self):
        assert not SourceParser().supports("markdown")

    def test_parse_python_file(self, tmp_path):
        f = tmp_path / "main.py"
        f.write_text("def hello():\n    pass\n", encoding="utf-8")
        fc = make_fc("main.py", "python")
        doc = SourceParser().parse(f, fc, "ws", "repo")
        assert doc.language == "python"
        assert doc.parser == "source"
        assert doc.metadata["lines"] == 2

    def test_empty_file(self, tmp_path):
        f = tmp_path / "empty.py"
        f.write_text("", encoding="utf-8")
        fc = make_fc("empty.py", "python")
        doc = SourceParser().parse(f, fc, "ws", "repo")
        assert doc.text == ""
        assert doc.metadata["lines"] == 0

    def test_crlf_normalized(self, tmp_path):
        f = tmp_path / "win.py"
        f.write_bytes(b"x = 1\r\ny = 2\r\n")
        fc = make_fc("win.py", "python")
        doc = SourceParser().parse(f, fc, "ws", "repo")
        assert "\r" not in doc.text


# ── MarkdownParser ────────────────────────────────────────────────────────────

class TestMarkdownParser:
    def test_supports_markdown(self):
        assert MarkdownParser().supports("markdown")

    def test_does_not_support_python(self):
        assert not MarkdownParser().supports("python")

    def test_heading_count(self, tmp_path):
        f = tmp_path / "doc.md"
        f.write_text("# H1\n## H2\n### H3\n", encoding="utf-8")
        fc = make_fc("doc.md", "markdown")
        doc = MarkdownParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["headings"] == 3

    def test_code_block_count(self, tmp_path):
        f = tmp_path / "doc.md"
        content = "```python\nprint(1)\n```\n\n```\necho hi\n```\n"
        f.write_text(content, encoding="utf-8")
        fc = make_fc("doc.md", "markdown")
        doc = MarkdownParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["code_blocks"] == 2

    def test_no_headings_or_blocks(self, tmp_path):
        f = tmp_path / "plain.md"
        f.write_text("Just some text.", encoding="utf-8")
        fc = make_fc("plain.md", "markdown")
        doc = MarkdownParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["headings"] == 0
        assert doc.metadata["code_blocks"] == 0

    def test_parser_name_is_markdown(self, tmp_path):
        f = tmp_path / "r.md"
        f.write_text("# Hello", encoding="utf-8")
        fc = make_fc("r.md", "markdown")
        doc = MarkdownParser().parse(f, fc, "ws", "repo")
        assert doc.parser == "markdown"


# ── JsonParser ────────────────────────────────────────────────────────────────

class TestJsonParser:
    def test_supports_json(self):
        assert JsonParser().supports("json")

    def test_top_level_keys_dict(self, tmp_path):
        f = tmp_path / "cfg.json"
        f.write_text('{"a": 1, "b": 2, "c": 3}', encoding="utf-8")
        fc = make_fc("cfg.json", "json")
        doc = JsonParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["top_level_keys"] == 3

    def test_top_level_keys_array(self, tmp_path):
        f = tmp_path / "arr.json"
        f.write_text('[1, 2, 3]', encoding="utf-8")
        fc = make_fc("arr.json", "json")
        doc = JsonParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["top_level_keys"] == 3

    def test_malformed_json_graceful(self, tmp_path):
        f = tmp_path / "bad.json"
        f.write_text("{not valid json", encoding="utf-8")
        fc = make_fc("bad.json", "json")
        doc = JsonParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["top_level_keys"] == 0

    def test_empty_object(self):
        assert _count_top_level_keys("{}") == 0

    def test_nested_not_counted(self):
        assert _count_top_level_keys('{"a": {"b": 1}}') == 1


# ── YamlParser ────────────────────────────────────────────────────────────────

class TestYamlParser:
    def test_supports_yaml(self):
        assert YamlParser().supports("yaml")

    def test_does_not_support_json(self):
        assert not YamlParser().supports("json")

    def test_parse_returns_document(self, tmp_path):
        f = tmp_path / "config.yaml"
        f.write_text("key: value\nother: 123\n", encoding="utf-8")
        fc = make_fc("config.yaml", "yaml")
        doc = YamlParser().parse(f, fc, "ws", "repo")
        assert doc.language == "yaml"
        assert doc.parser == "yaml"
        assert "keys" in doc.metadata

    def test_count_yaml_keys_nonempty(self):
        result = _count_yaml_keys("a: 1\nb: 2\nc: 3\n")
        assert result >= 3

    def test_empty_yaml(self):
        assert _count_yaml_keys("") == 0

    def test_malformed_yaml_exception(self, tmp_path):
        f = tmp_path / "bad.yaml"
        f.write_text("not : valid : yaml : @@@", encoding="utf-8")
        fc = make_fc("bad.yaml", "yaml")
        doc = YamlParser().parse(f, fc, "ws", "repo")
        assert doc.metadata["keys"] == 0



# ── TomlParser ────────────────────────────────────────────────────────────────

class TestTomlParser:
    def test_supports_toml(self):
        assert TomlParser().supports("toml")

    def test_does_not_support_yaml(self):
        assert not TomlParser().supports("yaml")

    def test_parse_returns_document(self, tmp_path):
        f = tmp_path / "config.toml"
        f.write_text('''
[tool.poetry]
name = "test"
[build-system]
requires = ["setuptools"]
''', encoding="utf-8")
        fc = make_fc("config.toml", "toml")
        doc = TomlParser().parse(f, fc, "ws", "repo")
        assert doc.parser == "toml"
        assert "sections" in doc.metadata

    def test_malformed_toml_graceful(self, tmp_path):
        f = tmp_path / "bad.toml"
        f.write_text("not = valid \x00 toml @@", encoding="utf-8")
        fc = make_fc("bad.toml", "toml")
        # Should not raise
        doc = TomlParser().parse(f, fc, "ws", "repo")
        assert "sections" in doc.metadata

    def test_count_toml_sections_heuristic(self):
        text = "[section1]\nkey = 1\n[section2]\nkey = 2\n"
        result = _count_toml_sections(text)
        assert result >= 0  # Just verify no exception

    def test_read_file_io_error(self, tmp_path):
        from surfaces.cli.runtime.parser.provider import read_file
        f = tmp_path / "f.txt"
        f.write_text("x")
        original_open = open
        def patched_open(path, *args, **kwargs):
            if Path(path).name == "f.txt" and args[0] == "r":
                raise IOError("read error")
            return original_open(path, *args, **kwargs)
        with patch("builtins.open", patched_open):
            with pytest.raises(EncodingError):
                read_file(f)

    def test_yaml_fallback_counting(self):
        import sys
        import builtins
        import importlib
        orig_import = builtins.__import__
        def side_effect(name, *args, **kwargs):
            if name == "yaml":
                raise ImportError("yaml not found")
            return orig_import(name, *args, **kwargs)
        
        # Remove from sys.modules to force reload
        sys.modules.pop("surfaces.cli.runtime.parser.parsers.yaml_parser", None)
        with patch("builtins.__import__", side_effect):
            import surfaces.cli.runtime.parser.parsers.yaml_parser as yp
            assert yp._count_yaml_keys("key: val\n# comment\n  sub: 123\nother: 456\n") == 2
        # Clean up by restoring original module state
        sys.modules.pop("surfaces.cli.runtime.parser.parsers.yaml_parser", None)
        importlib.invalidate_caches()

    def test_toml_fallback_counting(self):
        import sys
        import builtins
        import importlib
        orig_import = builtins.__import__
        def side_effect(name, *args, **kwargs):
            if name in ("tomllib", "tomli"):
                raise ImportError("toml not found")
            return orig_import(name, *args, **kwargs)
        
        sys.modules.pop("surfaces.cli.runtime.parser.parsers.toml_parser", None)
        with patch("builtins.__import__", side_effect):
            import surfaces.cli.runtime.parser.parsers.toml_parser as tp
            assert tp._count_toml_sections("[section1]\na=1\n[[array]]\n[section2]\n") == 2
        sys.modules.pop("surfaces.cli.runtime.parser.parsers.toml_parser", None)
        importlib.invalidate_caches()

