"""Helper utilities for deterministic ID generation and line counting."""
import hashlib
import uuid
from bisect import bisect_right as _bisect_right

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract


def make_chunk_id(doc_id: str, index: int) -> str:
    """Return a deterministic UUID5 for a chunk based on parent doc ID and index."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{doc_id}/chunk_{index}"))



def sha256_text(text: str) -> str:
    """Return the SHA-256 hex digest of the normalized text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# Line-start offsets for the file currently being chunked. The caller walks one
# document's declarations in a loop, so a one-entry memo turns the whole loop
# from O(declarations x filesize) into O(filesize).
#
# Keyed by object identity, and the tuple holds a reference to the text itself —
# that keeps it alive, so `is` can never match a different string that happened
# to reuse the address.
_LINE_STARTS_MEMO: tuple[str, list[int]] | None = None


def _line_starts(full_text: str) -> list[int]:
    """Char offset at which each line begins. `_line_starts(t)[i]` is line i+1."""
    global _LINE_STARTS_MEMO
    if _LINE_STARTS_MEMO is not None and _LINE_STARTS_MEMO[0] is full_text:
        return _LINE_STARTS_MEMO[1]

    starts = [0]
    pos = full_text.find("\n")
    while pos != -1:
        starts.append(pos + 1)
        pos = full_text.find("\n", pos + 1)
    _LINE_STARTS_MEMO = (full_text, starts)
    return starts


def line_range_of(full_text: str, start_char: int, end_char: int) -> tuple[int, int]:
    """
    Given char indices in full_text, return (start_line, end_line)
    as 1-indexed line numbers.

    Was `full_text[:start_char].count("\\n")`, which re-scanned the file from
    byte 0 for every declaration in it. On a vendored 9 MB sqlite3.c that is
    ~26s for one file and it compounds across a repo — `praxis build` looked
    hung. Same answer, binary search over a memoised line index instead.
    """
    starts = _line_starts(full_text)
    # Number of line-starts at or before start_char == lines before it, + 1.
    start_line = _bisect_right(starts, start_char)
    chunk_portion = full_text[start_char:end_char]
    # rstrip trailing newlines: a slice ending at column 0 of the next declaration carries
    # the previous line's terminator, which would inflate end_line by one. Line ranges are
    # inclusive (end_line = last line that actually contains content).
    end_line = start_line + chunk_portion.rstrip("\n").count("\n")
    return start_line, end_line
