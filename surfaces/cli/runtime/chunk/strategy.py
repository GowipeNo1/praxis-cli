"""Helper utilities for deterministic ID generation and line counting."""
import hashlib
import uuid

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract


def make_chunk_id(doc_id: str, index: int) -> str:
    """Return a deterministic UUID5 for a chunk based on parent doc ID and index."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{doc_id}/chunk_{index}"))



def sha256_text(text: str) -> str:
    """Return the SHA-256 hex digest of the normalized text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def line_range_of(full_text: str, start_char: int, end_char: int) -> tuple[int, int]:
    """
    Given char indices in full_text, return (start_line, end_line)
    as 1-indexed line numbers.
    """
    before_start = full_text[:start_char]
    chunk_portion = full_text[start_char:end_char]
    start_line = before_start.count("\n") + 1
    # rstrip trailing newlines: a slice ending at column 0 of the next declaration carries
    # the previous line's terminator, which would inflate end_line by one. Line ranges are
    # inclusive (end_line = last line that actually contains content).
    end_line = start_line + chunk_portion.rstrip("\n").count("\n")
    return start_line, end_line
