"""
LanguageDetector — maps file extensions to canonical language names.
Also provides binary-file detection via null-byte heuristic.
No external dependencies required.
"""
from pathlib import Path
from typing import Dict

EXTENSION_MAP: Dict[str, str] = {
    ".py":   "python",
    ".ts":   "typescript",
    ".tsx":  "tsx",
    ".js":   "javascript",
    ".jsx":  "jsx",
    ".go":   "go",
    ".rs":   "rust",
    ".java": "java",
    ".kt":   "kotlin",
    ".cpp":  "cpp",
    ".c":    "c",
    ".cs":   "csharp",
    ".md":   "markdown",
    ".json": "json",
    ".yaml": "yaml",
    ".yml":  "yaml",
    ".toml": "toml",
    ".sql":  "sql",
}

_BINARY_CHUNK = 8192


class LanguageDetector:
    """Stateless detector — safe to reuse across scans."""

    def detect(self, path: Path) -> str:
        """Return the canonical language name for *path* based on extension."""
        return EXTENSION_MAP.get(path.suffix.lower(), "unknown")

    def is_binary(self, path: Path) -> bool:
        """Return True if *path* appears to contain binary data."""
        try:
            with open(path, "rb") as fh:
                return b"\x00" in fh.read(_BINARY_CHUNK)
        except (IOError, OSError):
            return True  # Unreadable → treat as binary / skip
