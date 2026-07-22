"""
IgnoreResolver — applies .gitignore, .praxisignore, and built-in default
exclusions to decide which filesystem entries should be skipped during scanning.

Pattern matching is intentionally limited to the most common gitignore
semantics (wildcards, directory markers, negation) without requiring the
pathspec library.
"""
import fnmatch
from pathlib import Path
from typing import List, Tuple

from surfaces.cli.core.errors import IgnoreResolutionError


class IgnoreResolver:
    """Resolves ignore rules for a single repository root."""

    DEFAULT_IGNORED_DIRS = frozenset({
        ".git", "node_modules", "dist", "build", "coverage",
        "venv", "__pycache__", ".idea", ".vscode", "target",
        "bin", "obj", ".tox", ".pytest_cache", ".mypy_cache",
        ".ruff_cache", ".next", ".nuxt", ".svelte-kit",
    })

    def __init__(self, repo_path: Path):
        self.repo_path = repo_path.resolve()
        # Each entry is (pattern_string, is_negation)
        self._patterns: List[Tuple[str, bool]] = []
        self._load(".gitignore")
        self._load(".praxisignore")

    # ── loading ───────────────────────────────────────────────────────────
    def _load(self, filename: str) -> None:
        src = self.repo_path / filename
        if not src.exists():
            return
        try:
            content = src.read_text(encoding="utf-8", errors="replace")
        except (IOError, OSError) as exc:
            raise IgnoreResolutionError(f"Cannot read {filename}: {exc}")
        for raw in content.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            negate = line.startswith("!")
            pattern = line[1:].strip() if negate else line
            if pattern:
                self._patterns.append((pattern, negate))

    # ── public API ────────────────────────────────────────────────────────
    def should_ignore_dir(self, dir_path: Path) -> bool:
        """True when *dir_path* should be skipped entirely (not recursed)."""
        if dir_path.name in self.DEFAULT_IGNORED_DIRS:
            return True
        return self._evaluate(dir_path, is_dir=True)

    def should_ignore(self, file_path: Path) -> bool:
        """True when *file_path* should be excluded from the scan."""
        return self._evaluate(file_path, is_dir=False)

    # ── internals ─────────────────────────────────────────────────────────
    def _evaluate(self, path: Path, *, is_dir: bool) -> bool:
        try:
            rel_str = str(path.relative_to(self.repo_path)).replace("\\", "/")
        except ValueError:
            return False
        name = path.name
        result = False
        for pattern, negate in self._patterns:
            if self._matches(rel_str, name, pattern, is_dir=is_dir):
                result = not negate
        return result

    @staticmethod
    def _matches(rel: str, name: str, pattern: str, *, is_dir: bool) -> bool:
        # Directory-only suffix
        dir_only = pattern.endswith("/")
        if dir_only:
            if not is_dir:
                return False
            pattern = pattern.rstrip("/")
        # No slash → basename match only
        if "/" not in pattern:
            return fnmatch.fnmatch(name, pattern)
        # Full relative-path match (from repo root or any sub-path)
        return fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(rel, "*/" + pattern)
