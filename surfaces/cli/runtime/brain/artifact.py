"""Deterministic brain artifact writer/loader.

Every file is written with sorted keys, LF newlines, and rows sorted by id —
so `praxis build` run twice on the same source commit produces byte-identical
output (empty git diff). `brainHash` covers every file except manifest.json
itself (which embeds the hash), so tampering or corruption is detectable
before an agent is ever served from a pulled artifact.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from surfaces.cli.core.errors import BrainError
from surfaces.cli.runtime.contracts.brain_manifest_contract import (
    BRAIN_FORMAT_VERSION,
    BRAIN_SCHEMA_VERSION,
    BrainManifestContract,
    RepositorySource,
)
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract

MANIFEST_FILE = "manifest.json"
CLAIMS_FILE = "claims/claims.jsonl"
ENRICHED_CLAIMS_FILE = "claims/enriched.jsonl"
NODES_FILE = "graph/nodes.jsonl"
EDGES_FILE = "graph/edges.jsonl"


def _jsonl(records: List[Dict]) -> bytes:
    lines = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in records]
    return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")


def _compute_hash(files: Dict[str, bytes]) -> str:
    """sha256 over sorted (path, bytes) pairs — order-independent of dict insertion."""
    h = hashlib.sha256()
    for path in sorted(files.keys()):
        h.update(path.encode("utf-8"))
        h.update(b"\x00")
        h.update(files[path])
        h.update(b"\x00")
    return h.hexdigest()


@dataclass
class LoadedBrain:
    manifest: BrainManifestContract
    entities: List[EntityContract]
    claims: List[ClaimContract]
    relationships: List[RelationshipContract]
    brain_dir: Path

    def verify(self) -> None:
        """Re-hash the artifact and compare against the manifest. Raises on mismatch."""
        files = _collect_hashable_files(self.brain_dir)
        actual = _compute_hash(files)
        if actual != self.manifest.brain_hash:
            raise BrainError(
                f"Brain artifact at {self.brain_dir} failed integrity check "
                f"(expected {self.manifest.brain_hash[:12]}..., got {actual[:12]}...). "
                f"It may be corrupted or tampered — re-run `praxis pull`."
            )


def _collect_hashable_files(brain_dir: Path) -> Dict[str, bytes]:
    """Every file under brain_dir except manifest.json and .git, as {relpath: bytes}."""
    files: Dict[str, bytes] = {}
    for p in brain_dir.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(brain_dir).as_posix()
        if rel == MANIFEST_FILE or rel.startswith(".git/") or rel == ".git":
            continue
        files[rel] = p.read_bytes()
    return files


def write_artifact(
    brain_dir: Path,
    *,
    workspace_id: str,
    workspace_name: str,
    repositories: List[RepositorySource],
    entities: List[EntityContract],
    claims: List[ClaimContract],
    relationships: List[RelationshipContract],
    skills: Optional[Dict[str, str]] = None,
    decisions: Optional[Dict[str, str]] = None,
    enriched_claims: Optional[List[ClaimContract]] = None,
) -> BrainManifestContract:
    """Write a deterministic brain artifact to `brain_dir`. Returns the manifest."""
    brain_dir.mkdir(parents=True, exist_ok=True)

    entities_sorted = sorted(entities, key=lambda e: e.id)
    claims_sorted = sorted(claims, key=lambda c: c.id)
    rels_sorted = sorted(relationships, key=lambda r: r.id)

    files: Dict[str, bytes] = {
        CLAIMS_FILE: _jsonl([c.to_dict() for c in claims_sorted]),
        NODES_FILE: _jsonl([e.to_dict() for e in entities_sorted]),
        EDGES_FILE: _jsonl([r.to_dict() for r in rels_sorted]),
    }

    enriched_hash: Optional[str] = None
    if enriched_claims:
        enriched_sorted = sorted(enriched_claims, key=lambda c: c.id)
        enriched_bytes = _jsonl([c.to_dict() for c in enriched_sorted])
        files[ENRICHED_CLAIMS_FILE] = enriched_bytes
        enriched_hash = hashlib.sha256(enriched_bytes).hexdigest()

    for name, content in (skills or {}).items():
        files[f"skills/{name}"] = content.encode("utf-8")
    for name, content in (decisions or {}).items():
        files[f"decisions/{name}"] = content.encode("utf-8")

    # Clear stale files from a previous build (e.g. a skill that no longer
    # applies) before writing the new set — keeps the artifact exactly
    # equal to `files`, not a superset across rebuilds.
    for existing in _collect_hashable_files(brain_dir):
        if existing not in files:
            (brain_dir / existing).unlink(missing_ok=True)

    for rel_path, content in files.items():
        target = brain_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    brain_hash = _compute_hash(files)

    manifest = BrainManifestContract(
        brain_version=BRAIN_FORMAT_VERSION,
        compiler_version=BRAIN_FORMAT_VERSION,
        schema_version=BRAIN_SCHEMA_VERSION,
        workspace_id=workspace_id,
        workspace_name=workspace_name,
        repositories=repositories,
        brain_hash=brain_hash,
        enriched_hash=enriched_hash,
        knowledge_nodes=len(entities_sorted),
        claims=len(claims_sorted),
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    (brain_dir / MANIFEST_FILE).write_text(
        json.dumps(manifest.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def load_artifact(brain_dir: Path, *, verify: bool = True) -> LoadedBrain:
    """Load a brain artifact from disk. Verifies brainHash unless `verify=False`."""
    manifest_path = brain_dir / MANIFEST_FILE
    if not manifest_path.exists():
        raise BrainError(f"No brain artifact at {brain_dir}. Run `praxis build` or `praxis pull` first.")
    try:
        manifest = BrainManifestContract.from_dict(json.loads(manifest_path.read_text(encoding="utf-8")))
    except json.JSONDecodeError as exc:
        raise BrainError(f"Corrupt brain manifest at {manifest_path}: {exc}")
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        # A structurally-different manifest (older/newer format, or a truncated
        # write) parses as JSON but breaks from_dict. Fail closed with a clear
        # message so `praxis mcp` degrades cleanly instead of dumping a traceback
        # into the agent's server log (S-R10).
        raise BrainError(
            f"Incompatible or corrupt brain manifest at {manifest_path} ({exc}). "
            f"Re-run `praxis build` or `praxis pull`."
        )

    entities = _load_jsonl(brain_dir / NODES_FILE, EntityContract.from_dict)
    claims = _load_jsonl(brain_dir / CLAIMS_FILE, ClaimContract.from_dict)
    relationships = _load_jsonl(brain_dir / EDGES_FILE, RelationshipContract.from_dict)

    brain = LoadedBrain(
        manifest=manifest, entities=entities, claims=claims,
        relationships=relationships, brain_dir=brain_dir,
    )
    if verify:
        brain.verify()
    return brain


def _load_jsonl(path: Path, from_dict) -> List:
    if not path.exists():
        return []
    out = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(from_dict(json.loads(line)))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            # A corrupt row must fail closed here, before verify() would — a raw
            # JSONDecodeError escaping load_artifact dumps a traceback into the
            # agent's server log instead of a clear "re-pull" message (S-R10).
            raise BrainError(
                f"Corrupt brain artifact: {path.name} line {lineno} is unreadable "
                f"({exc}). Re-run `praxis build` or `praxis pull`."
            )
    return out
