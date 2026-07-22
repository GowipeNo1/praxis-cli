"""Tests for IgnoreResolver — Sprint 33."""
import pytest
from pathlib import Path
from unittest.mock import patch

from surfaces.cli.runtime.scanner.ignore import IgnoreResolver
from surfaces.cli.core.errors import IgnoreResolutionError


def make_resolver(repo: Path, gitignore: str = "", praxisignore: str = "") -> IgnoreResolver:
    if gitignore:
        (repo / ".gitignore").write_text(gitignore, encoding="utf-8")
    if praxisignore:
        (repo / ".praxisignore").write_text(praxisignore, encoding="utf-8")
    return IgnoreResolver(repo)


class TestDefaultIgnoredDirs:
    @pytest.mark.parametrize("dirname", [
        ".git", "node_modules", "dist", "build", "coverage",
        "venv", "__pycache__", ".idea", ".vscode", "target", "bin", "obj",
    ])
    def test_default_dir_ignored(self, dirname, tmp_path):
        d = tmp_path / dirname
        d.mkdir()
        r = IgnoreResolver(tmp_path)
        assert r.should_ignore_dir(d)

    def test_non_default_dir_not_ignored(self, tmp_path):
        d = tmp_path / "src"
        d.mkdir()
        r = IgnoreResolver(tmp_path)
        assert not r.should_ignore_dir(d)

    def test_normal_file_not_ignored_by_default(self, tmp_path):
        f = tmp_path / "main.py"
        f.write_text("x = 1")
        r = IgnoreResolver(tmp_path)
        assert not r.should_ignore(f)


class TestGitignorePatterns:
    def test_simple_filename_pattern(self, tmp_path):
        f = tmp_path / "secret.env"
        f.write_text("API=key")
        r = make_resolver(tmp_path, gitignore="*.env")
        assert r.should_ignore(f)

    def test_gitignore_does_not_ignore_unmatched_file(self, tmp_path):
        f = tmp_path / "main.py"
        f.write_text("x = 1")
        r = make_resolver(tmp_path, gitignore="*.env")
        assert not r.should_ignore(f)

    def test_no_gitignore_file_ok(self, tmp_path):
        f = tmp_path / "main.py"
        f.write_text("x = 1")
        r = IgnoreResolver(tmp_path)  # no .gitignore
        assert not r.should_ignore(f)

    def test_comment_lines_ignored(self, tmp_path):
        f = tmp_path / "logs.txt"
        f.write_text("log")
        r = make_resolver(tmp_path, gitignore="# this is a comment\nlogs.txt")
        assert r.should_ignore(f)

    def test_blank_lines_skipped(self, tmp_path):
        f = tmp_path / "skip.py"
        f.write_text("x")
        r = make_resolver(tmp_path, gitignore="\n\n\nskip.py\n\n")
        assert r.should_ignore(f)

    def test_negation_pattern(self, tmp_path):
        f = tmp_path / "important.log"
        f.write_text("keep")
        r = make_resolver(tmp_path, gitignore="*.log\n!important.log")
        assert not r.should_ignore(f)

    def test_directory_pattern_only_matches_dirs(self, tmp_path):
        d = tmp_path / "logs"
        d.mkdir()
        f = tmp_path / "logs.txt"
        f.write_text("x")
        r = make_resolver(tmp_path, gitignore="logs/")
        assert r.should_ignore_dir(d)
        assert not r.should_ignore(f)

    def test_nested_path_matching(self, tmp_path):
        sub = tmp_path / "src"
        sub.mkdir()
        f = sub / "secret.key"
        f.write_text("key")
        r = make_resolver(tmp_path, gitignore="*.key")
        assert r.should_ignore(f)

    def test_wildcard_matches_multiple_extensions(self, tmp_path):
        f1 = tmp_path / "file.log"
        f2 = tmp_path / "other.log"
        for f in (f1, f2):
            f.write_text("log")
        r = make_resolver(tmp_path, gitignore="*.log")
        assert r.should_ignore(f1)
        assert r.should_ignore(f2)

    def test_io_error_on_gitignore_raises(self, tmp_path):
        from pathlib import Path
        (tmp_path / ".gitignore").write_text("*.py")
        original_read_text = Path.read_text

        def failing_read_text(self_path, **kwargs):
            if self_path.name == ".gitignore":
                raise IOError("permission denied")
            return original_read_text(self_path, **kwargs)

        with patch.object(Path, "read_text", failing_read_text):
            with pytest.raises(IgnoreResolutionError):
                IgnoreResolver(tmp_path)


class TestPraxisignorePatterns:
    def test_praxisignore_pattern_respected(self, tmp_path):
        f = tmp_path / "internal.md"
        f.write_text("private docs")
        r = make_resolver(tmp_path, praxisignore="internal.md")
        assert r.should_ignore(f)

    def test_no_praxisignore_ok(self, tmp_path):
        f = tmp_path / "main.py"
        f.write_text("x")
        r = IgnoreResolver(tmp_path)
        assert not r.should_ignore(f)

    def test_both_gitignore_and_praxisignore_applied(self, tmp_path):
        f1 = tmp_path / "debug.log"
        f2 = tmp_path / "scratch.tmp"
        f1.write_text("log")
        f2.write_text("tmp")
        r = make_resolver(tmp_path, gitignore="*.log", praxisignore="*.tmp")
        assert r.should_ignore(f1)
        assert r.should_ignore(f2)

    def test_unicode_in_ignore_file(self, tmp_path):
        f = tmp_path / "résumé.pdf"
        f.write_bytes(b"pdf")
        r = make_resolver(tmp_path, praxisignore="résumé.pdf")
        assert r.should_ignore(f)
