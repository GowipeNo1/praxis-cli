"""GitHub-threads connector — ingest issue/PR discussion into the pipeline.

Two responsibilities, deliberately separated:

  fetch_threads(...)   network, one-time, writes raw JSON to a cache dir.
  ingest(...)          pure, offline, deterministic: cached JSON -> Documents + Chunks.

Every emitted chunk carries its real GitHub permalink in metadata["url"] — that
is what makes the eventual skill citations clickable. Chunks are tagged
language="conversation" so the ConversationCompiler (D3) claims them; until that
provider exists they fall through to the TextCompiler harmlessly.

Fetch uses stdlib urllib with a bearer token from GITHUB_TOKEN (optional — works
unauthenticated at 60 req/hr, authenticated at 5000). No third-party deps.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract

GITHUB_API = "https://api.github.com"
LANGUAGE = "conversation"
_NS = uuid.NAMESPACE_URL


# ── fetch (network) ──────────────────────────────────────────────────────────

def _get(url: str, token: Optional[str]) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "praxis-connector",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # 403 with rate-limit reset, or transient 5xx — back off once.
            if exc.code in (403, 429, 502, 503) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise RuntimeError(f"GitHub API {exc.code} for {url}: {exc.read()[:200]!r}") from exc
    raise RuntimeError(f"GitHub API failed after retries: {url}")


def fetch_threads(
    repo: str,
    cache_dir: Path,
    *,
    max_threads: int = 40,
    min_comments: int = 4,
    token: Optional[str] = None,
) -> Path:
    """Fetch the highest-discussion issues/PRs (+ their comments) into cache_dir.

    Writes cache_dir/threads/<number>.json = {"issue": {...}, "comments": [...]}
    and cache_dir/index.json. Returns cache_dir. Reproducible: re-reading the
    cache never hits the network.
    """
    cache_dir = Path(cache_dir)
    (cache_dir / "threads").mkdir(parents=True, exist_ok=True)

    # sort=comments&direction=desc puts the messiest, most-discussed threads first.
    listing = _get(
        f"{GITHUB_API}/repos/{repo}/issues"
        f"?state=all&sort=comments&direction=desc&per_page=100",
        token,
    )

    kept: List[Dict[str, Any]] = []
    for issue in listing:
        if issue.get("comments", 0) < min_comments:
            continue
        number = issue["number"]
        comments = _get(
            f"{GITHUB_API}/repos/{repo}/issues/{number}/comments?per_page=100", token
        )
        (cache_dir / "threads" / f"{number}.json").write_text(
            json.dumps({"issue": issue, "comments": comments}, indent=2), encoding="utf-8"
        )
        kept.append({
            "number": number,
            "title": issue.get("title", ""),
            "comments": len(comments),
            "is_pr": "pull_request" in issue,
        })
        if len(kept) >= max_threads:
            break

    index = {"repo": repo, "thread_count": len(kept), "threads": kept}
    (cache_dir / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    return cache_dir


# ── ingest (pure, offline, deterministic) ────────────────────────────────────

def _doc_id(workspace: str, repo: str, path: str) -> str:
    return str(uuid.uuid5(_NS, f"{workspace}/{repo}/{path}"))


def _chunk_id(workspace: str, repo: str, path: str, index: int) -> str:
    return str(uuid.uuid5(_NS, f"{workspace}/{repo}/{path}/{index}"))


def _checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _end_line(text: str) -> int:
    return max(1, text.count("\n") + 1)


def load_thread_files(cache_dir: Path) -> List[Dict[str, Any]]:
    """Load cached thread JSONs, sorted by thread number for determinism."""
    threads_dir = Path(cache_dir) / "threads"
    files = sorted(threads_dir.glob("*.json"), key=lambda p: int(p.stem))
    return [json.loads(p.read_text(encoding="utf-8")) for p in files]


def thread_to_document(thread: Dict[str, Any], workspace: str, repo: str) -> DocumentContract:
    issue = thread["issue"]
    number = issue["number"]
    path = f"threads/{number}"
    body = issue.get("body") or ""
    full_text = "\n\n".join(
        [f"# {issue.get('title','')}", body]
        + [(c.get("body") or "") for c in thread["comments"]]
    )
    return DocumentContract(
        id=_doc_id(workspace, repo, path),
        workspace=workspace,
        repository=repo,
        path=path,
        language=LANGUAGE,
        mime_type="text/markdown",
        parser="github_threads",
        encoding="utf-8",
        checksum=_checksum(full_text),
        size=len(full_text.encode("utf-8")),
        modified_at=issue.get("updated_at") or issue.get("created_at") or "",
        text=full_text,
        metadata={
            "kind": "pr" if "pull_request" in issue else "issue",
            "number": number,
            "title": issue.get("title", ""),
            "url": issue.get("html_url", ""),
            "state": issue.get("state", ""),
        },
    )


def thread_to_chunks(thread: Dict[str, Any], workspace: str, repo: str) -> List[ChunkContract]:
    """One chunk per authored turn (issue body, then each comment).

    Each chunk carries author + real permalink URL in metadata — the seed of a
    clickable, evidence-cited claim.
    """
    issue = thread["issue"]
    number = issue["number"]
    path = f"threads/{number}"
    doc_id = _doc_id(workspace, repo, path)
    title = issue.get("title", "")

    turns: List[Tuple[str, str, str, str, str]] = []
    # (kind, author, url, created_at, body)
    body = issue.get("body") or ""
    if body.strip():
        turns.append((
            "pr" if "pull_request" in issue else "issue",
            (issue.get("user") or {}).get("login", ""),
            issue.get("html_url", ""),
            issue.get("created_at", ""),
            body,
        ))
    for c in thread["comments"]:
        cbody = c.get("body") or ""
        if not cbody.strip():
            continue
        turns.append((
            "comment",
            (c.get("user") or {}).get("login", ""),
            c.get("html_url", ""),
            c.get("created_at", ""),
            cbody,
        ))

    chunks: List[ChunkContract] = []
    for index, (kind, author, url, created_at, text) in enumerate(turns):
        chunks.append(ChunkContract(
            id=_chunk_id(workspace, repo, path, index),
            document_id=doc_id,
            workspace=workspace,
            repository=repo,
            path=path,
            language=LANGUAGE,
            index=index,
            start_line=1,
            end_line=_end_line(text),
            checksum=_checksum(text),
            text=text,
            metadata={
                "kind": kind,
                "author": author,
                "url": url,
                "created_at": created_at,
                "thread_number": number,
                "thread_title": title,
            },
        ))
    return chunks


def ingest(
    cache_dir: Path, workspace: str, repo: str
) -> Tuple[List[DocumentContract], List[ChunkContract]]:
    """Cached JSON -> (documents, chunks). Pure, offline, deterministic."""
    documents: List[DocumentContract] = []
    chunks: List[ChunkContract] = []
    for thread in load_thread_files(cache_dir):
        documents.append(thread_to_document(thread, workspace, repo))
        chunks.extend(thread_to_chunks(thread, workspace, repo))
    return documents, chunks
