"""Local-docs connector — ingest a repo's own markdown docs, fully offline.

The partner path (ADR-0005): extract a team's conventions from its OWN repo
(CONTRIBUTING, ADRs, README, docs/) with NO network and NO third-party LLM — his
code never leaves his machine. Mirrors `github_threads.ingest` shape so the rest
of the pipeline is unchanged:

  ingest(repo_path, workspace, repo) -> (documents, chunks)

One chunk per prose paragraph, tagged language="conversation" so the proven
ConversationCompiler claims verbatim rule-spans from it. Each chunk carries a
file+line permalink in metadata["url"] (`<relpath>#L<start>-L<end>`) — the local
equivalent of a clickable citation, host-agnostic (works for GitLab/Bitbucket/
plain-local repos alike). Faithfulness rides for free: the extractor only ever
returns substrings of chunk.text, and evidence_url flows from metadata["url"].
"""
from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path
from typing import Iterator, List, Tuple

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract

LANGUAGE = "conversation"
_NS = uuid.NAMESPACE_URL
# Doc files whose prose is worth mining for conventions.
_DOC_GLOBS = ("*.md", "*.markdown")
# Directories that are never a team's own authored docs.
# ".praxis" holds OUR OWN generated skill markdown — ingesting it makes the brain cite
# itself as evidence and double-counts on every rebuild.
_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
              "dist", "build", ".ruff_cache", "site-packages", ".praxis",
              # Third-party source copied into the tree. It is not this company's
              # knowledge, and it is what pushed the brain artifact past the
              # gateway's upload limit (413) — a vendored sqlite3.c amalgamation
              # alone is 9 MB of claims nobody will ever ask about.
              "vendored", "vendor", "third_party", "thirdparty", "external",
              ".next", ".nuxt", "target", ".terraform", "Pods"}

# A source file this large is generated, minified, or an amalgamation — never
# something a human wrote and might ask about. Skipping it keeps the brain
# small and the build fast.
MAX_SOURCE_BYTES = 1_000_000


def _checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _doc_id(workspace: str, repo: str, path: str) -> str:
    return str(uuid.uuid5(_NS, f"{workspace}/{repo}/{path}"))


def _chunk_id(workspace: str, repo: str, path: str, index: int) -> str:
    return str(uuid.uuid5(_NS, f"{workspace}/{repo}/{path}/{index}"))


def _iter_doc_files(root: Path) -> Iterator[Path]:
    """Yield markdown files under root, deterministically, skipping vendor dirs."""
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in _SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.suffix.lower() in {".md", ".markdown"}:
            yield path


# A line that begins a new logical unit inside a paragraph: a list item
# (-, *, + or "1.") or a blockquote/heading. Everything else is a hard-wrap
# continuation of the line above and is joined back with a space.
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|>|#)")


def _unwrap(block_lines: List[str]) -> str:
    """Join hard-wrapped continuation lines with a space, but keep list items
    (and quotes/headings) on their own lines. So a sentence wrapped across two
    source lines becomes one span, while a bulleted rule stays one rule per line
    — the source of the "truncated fragment" bug (S-R5)."""
    out: List[str] = []
    for line in block_lines:
        s = line.strip()
        if not out or _LIST_ITEM.match(line):
            out.append(s)
        else:
            out[-1] = f"{out[-1]} {s}"
    return "\n".join(out)


def _paragraphs(text: str) -> Iterator[Tuple[int, int, str]]:
    """Yield (1-based start_line, end_line, unwrapped_text) per blank-line block.

    start/end are the ORIGINAL source line numbers (so the permalink still
    resolves to the quoted words); the text has intra-paragraph hard wraps
    unwrapped so the extractor sentence-splits whole sentences, not wrap
    fragments."""
    lines = text.splitlines()
    start: int | None = None
    buf: List[str] = []
    for i, line in enumerate(lines, start=1):
        if line.strip():
            if start is None:
                start = i
            buf.append(line)
        elif buf:
            yield start, start + len(buf) - 1, _unwrap(buf)
            start, buf = None, []
    if buf and start is not None:
        yield start, start + len(buf) - 1, _unwrap(buf)


def file_to_chunks(path: Path, root: Path, workspace: str, repo: str) -> List[ChunkContract]:
    relpath = path.relative_to(root).as_posix()
    text = path.read_text(encoding="utf-8", errors="ignore")
    doc_id = _doc_id(workspace, repo, relpath)
    chunks: List[ChunkContract] = []
    for index, (start_line, end_line, block) in enumerate(_paragraphs(text)):
        anchor = f"#L{start_line}" if end_line == start_line else f"#L{start_line}-L{end_line}"
        chunks.append(ChunkContract(
            id=_chunk_id(workspace, repo, relpath, index),
            document_id=doc_id,
            workspace=workspace,
            repository=repo,
            path=relpath,
            language=LANGUAGE,
            index=index,
            start_line=start_line,
            end_line=end_line,
            checksum=_checksum(block),
            text=block,
            metadata={
                "kind": "doc",
                "url": f"{relpath}{anchor}",
                "doc_path": relpath,
            },
        ))
    return chunks


def file_to_document(path: Path, root: Path, workspace: str, repo: str) -> DocumentContract:
    relpath = path.relative_to(root).as_posix()
    text = path.read_text(encoding="utf-8", errors="ignore")
    return DocumentContract(
        id=_doc_id(workspace, repo, relpath),
        workspace=workspace,
        repository=repo,
        path=relpath,
        language=LANGUAGE,
        mime_type="text/markdown",
        parser="local_docs",
        encoding="utf-8",
        checksum=_checksum(text),
        size=len(text.encode("utf-8")),
        modified_at="",
        text=text,
        metadata={"kind": "doc", "url": relpath},
    )


def ingest(
    repo_path: Path, workspace: str, repo: str
) -> Tuple[List[DocumentContract], List[ChunkContract]]:
    """Repo markdown docs -> (documents, chunks). Pure, offline, deterministic."""
    root = Path(repo_path)
    documents: List[DocumentContract] = []
    chunks: List[ChunkContract] = []
    for path in _iter_doc_files(root):
        documents.append(file_to_document(path, root, workspace, repo))
        chunks.extend(file_to_chunks(path, root, workspace, repo))
    return documents, chunks
