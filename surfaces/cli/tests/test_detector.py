"""Tests for LanguageDetector — Sprint 33."""
import pytest
from pathlib import Path
from unittest.mock import patch, mock_open

from surfaces.cli.runtime.scanner.detector import LanguageDetector, EXTENSION_MAP


@pytest.fixture
def detector():
    return LanguageDetector()


class TestLanguageDetection:
    """One test per supported extension plus edge cases."""

    @pytest.mark.parametrize("ext,expected", [
        (".py",   "python"),
        (".ts",   "typescript"),
        (".tsx",  "tsx"),
        (".js",   "javascript"),
        (".jsx",  "jsx"),
        (".go",   "go"),
        (".rs",   "rust"),
        (".java", "java"),
        (".kt",   "kotlin"),
        (".cpp",  "cpp"),
        (".c",    "c"),
        (".cs",   "csharp"),
        (".md",   "markdown"),
        (".json", "json"),
        (".yaml", "yaml"),
        (".yml",  "yaml"),
        (".toml", "toml"),
        (".sql",  "sql"),
    ])
    def test_supported_extension(self, detector, tmp_path, ext, expected):
        f = tmp_path / f"file{ext}"
        f.write_text("content")
        assert detector.detect(f) == expected

    def test_unknown_extension(self, detector, tmp_path):
        f = tmp_path / "file.xyz"
        f.write_text("x")
        assert detector.detect(f) == "unknown"

    def test_no_extension(self, detector, tmp_path):
        f = tmp_path / "Makefile"
        f.write_text("all:")
        assert detector.detect(f) == "unknown"

    def test_uppercase_extension_detected(self, detector, tmp_path):
        f = tmp_path / "MODULE.PY"
        f.write_text("x = 1")
        assert detector.detect(f) == "python"

    def test_mixed_case_extension(self, detector, tmp_path):
        f = tmp_path / "Script.Ts"
        f.write_text("const x = 1")
        assert detector.detect(f) == "typescript"

    def test_detect_returns_string(self, detector, tmp_path):
        f = tmp_path / "data.json"
        f.write_text("{}")
        result = detector.detect(f)
        assert isinstance(result, str)

    def test_extension_map_completeness(self):
        expected_keys = {
            ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs",
            ".java", ".kt", ".cpp", ".c", ".cs", ".md", ".json",
            ".yaml", ".yml", ".toml", ".sql",
        }
        assert expected_keys == set(EXTENSION_MAP.keys())


class TestBinaryDetection:
    def test_text_file_not_binary(self, detector, tmp_path):
        f = tmp_path / "hello.py"
        f.write_text("print('hello world')", encoding="utf-8")
        assert not detector.is_binary(f)

    def test_null_byte_detected_as_binary(self, detector, tmp_path):
        f = tmp_path / "data.bin"
        f.write_bytes(b"header\x00binary_data")
        assert detector.is_binary(f)

    def test_empty_file_not_binary(self, detector, tmp_path):
        f = tmp_path / "empty.txt"
        f.write_bytes(b"")
        assert not detector.is_binary(f)

    def test_large_text_not_binary(self, detector, tmp_path):
        f = tmp_path / "big.txt"
        f.write_text("a" * 100_000, encoding="utf-8")
        assert not detector.is_binary(f)

    def test_unreadable_file_treated_as_binary(self, detector, tmp_path):
        f = tmp_path / "locked.bin"
        f.write_bytes(b"x")
        with patch("builtins.open", side_effect=IOError("permission")):
            assert detector.is_binary(f)

    def test_fully_null_file_is_binary(self, detector, tmp_path):
        f = tmp_path / "zeros.bin"
        f.write_bytes(b"\x00" * 512)
        assert detector.is_binary(f)
