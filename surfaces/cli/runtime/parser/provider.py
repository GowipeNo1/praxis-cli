"""
Shared parser utilities: encoding detection, file reading, text normalization,
MIME type mapping, and deterministic document ID generation.
"""
import codecs
import uuid
from pathlib import Path
from typing import Tuple

from surfaces.cli.core.errors import EncodingError


# ── MIME type map ─────────────────────────────────────────────────────────────
MIME_MAP = {
    "python":     "text/x-python",
    "typescript": "text/typescript",
    "tsx":        "text/typescript",
    "javascript": "text/javascript",
    "jsx":        "text/javascript",
    "go":         "text/x-go",
    "rust":       "text/x-rust",
    "java":       "text/x-java",
    "kotlin":     "text/x-kotlin",
    "cpp":        "text/x-c++src",
    "c":          "text/x-csrc",
    "csharp":     "text/x-csharp",
    "markdown":   "text/markdown",
    "json":       "application/json",
    "yaml":       "text/yaml",
    "toml":       "application/toml",
    "sql":        "text/x-sql",
    "unknown":    "text/plain",
}


def mime_for(language: str) -> str:
    """Return the MIME type string for a canonical language name."""
    return MIME_MAP.get(language, "text/plain")


# ── Encoding detection ────────────────────────────────────────────────────────
def detect_encoding(path: Path) -> str:
    """
    Detect the character encoding of *path* by examining raw bytes.

    Returns one of: utf-8, utf-8-sig, utf-16, latin-1.
    Binary files are assumed to have been filtered upstream.
    """
    try:
        with open(path, "rb") as fh:
            raw = fh.read(4096)
    except (IOError, OSError) as exc:
        raise EncodingError(f"Cannot open {path} for encoding detection: {exc}")

    # BOM probing — order matters
    if raw[:3] == b"\xef\xbb\xbf":
        return "utf-8-sig"
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "utf-16"
    # Try UTF-8 with an incremental decoder so a multibyte character split across the
    # 4096-byte sample boundary (a truncated trailing sequence) isn't misread as latin-1.
    try:
        codecs.getincrementaldecoder("utf-8")().decode(raw)  # final=False: tolerates a partial tail
        return "utf-8"
    except UnicodeDecodeError:
        return "latin-1"


# ── File reading ──────────────────────────────────────────────────────────────
def read_file(path: Path) -> Tuple[str, str]:
    """
    Read *path* and return (normalized_text, detected_encoding).
    Line endings are normalised to LF.
    """
    encoding = detect_encoding(path)
    codec = encoding  # Python's utf-8-sig codec strips BOM automatically
    try:
        with open(path, "r", encoding=codec, errors="replace") as fh:
            text = fh.read()
    except (IOError, OSError) as exc:
        raise EncodingError(f"Cannot read {path}: {exc}")
    return normalize_text(text), encoding


def normalize_text(text: str) -> str:
    """Normalise CRLF and bare CR to LF. Preserve all other characters."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


# ── Document ID ───────────────────────────────────────────────────────────────
def make_document_id(workspace: str, repository: str, path: str) -> str:
    """Return a deterministic UUID5 for the given (workspace, repository, path) triple."""
    key = f"{workspace}/{repository}/{path}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, key))
