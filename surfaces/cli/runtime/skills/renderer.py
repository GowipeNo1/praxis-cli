"""Renders compiled knowledge into markdown skill files.

Three templates for Sprint 49-B:
  - architecture-overview.md — entity kinds, repositories, top hotspots/coupling
  - module-ownership.md      — per-file ownership, churn, instability (git-history claims)
  - key-decisions.md         — Policy/ADR entities extracted from markdown docs

All inputs are re-sorted here so rendering is deterministic regardless of
caller ordering.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract

_HISTORY_PREDICATES = {
    "is_change_hotspot",
    "co_changes_with",
    "primarily_owned_by",
    "is_frequently_fixed",
}


def render_skills(
    entities: List[EntityContract],
    claims: List[ClaimContract],
    relationships: List[RelationshipContract],
) -> Dict[str, str]:
    """Return {filename: markdown} for skills/, including the SKILLS.md index."""
    sections = {
        "architecture-overview.md": _render_architecture(entities, relationships),
        "module-ownership.md": _render_ownership(claims),
        "key-decisions.md": _render_decisions(entities, claims),
    }
    sections["SKILLS.md"] = _render_index(sections)
    return sections


def render_decisions(entities: List[EntityContract]) -> Dict[str, str]:
    """One markdown file per Policy/decision entity, for decisions/."""
    out: Dict[str, str] = {}
    policies = sorted(
        (e for e in entities if e.kind == "Policy"), key=lambda e: e.name
    )
    for e in policies:
        slug = _slugify(e.name)
        out[f"{slug}.md"] = (
            f"# {e.name}\n\n"
            f"**Repository:** {e.repository}\n"
            f"**Document:** {e.document}\n\n"
            f"Extracted from documentation as an architectural decision / policy.\n"
        )
    return out


# ── templates ─────────────────────────────────────────────────────────────────

def _render_index(sections: Dict[str, str]) -> str:
    lines = ["# Skills Index\n", "Evidence-cited summaries compiled from this workspace's Company Brain.\n"]
    for name in sorted(sections.keys()):
        title = name.replace(".md", "").replace("-", " ").title()
        lines.append(f"- [{title}]({name})")
    return "\n".join(lines) + "\n"


def _render_architecture(
    entities: List[EntityContract], relationships: List[RelationshipContract]
) -> str:
    by_kind: Dict[str, int] = defaultdict(int)
    by_repo: Dict[str, int] = defaultdict(int)
    for e in entities:
        by_kind[e.kind] += 1
        by_repo[e.repository] += 1

    lines = ["# Architecture Overview\n"]
    if by_repo:
        lines.append("## Repositories\n")
        for repo, count in sorted(by_repo.items()):
            lines.append(f"- **{repo}** — {count} entities")
        lines.append("")
    if by_kind:
        lines.append("## Entity kinds\n")
        for kind, count in sorted(by_kind.items()):
            lines.append(f"- {kind}: {count}")
        lines.append("")
    if relationships:
        lines.append(f"## Relationships\n\n{len(relationships)} structural/semantic links compiled.\n")
    if len(lines) == 1:
        lines.append("_No entities compiled yet. Run `praxis build` after `praxis compile`._\n")
    return "\n".join(lines)


def _render_ownership(claims: List[ClaimContract]) -> str:
    history_claims = [c for c in claims if c.predicate in _HISTORY_PREDICATES]
    by_file: Dict[str, List[ClaimContract]] = defaultdict(list)
    for c in history_claims:
        by_file[c.subject].append(c)

    lines = ["# Module Ownership & Change History\n"]
    if not by_file:
        lines.append(
            "_No git-history claims yet. Run `praxis history scan <repo>` "
            "then rebuild the brain._\n"
        )
        return "\n".join(lines)

    lines.append(
        "Beyond-checkout signal: history a source tree alone cannot show — "
        "churn, hidden coupling, ownership, instability.\n"
    )
    for path in sorted(by_file.keys()):
        lines.append(f"## `{path}`\n")
        for c in sorted(by_file[path], key=lambda x: x.predicate):
            statement = c.metadata.get("human_readable", f"{c.subject} {c.predicate} {c.object}")
            lines.append(f"- ({c.confidence:.2f}) {statement}")
        lines.append("")
    return "\n".join(lines)


def _render_decisions(entities: List[EntityContract], claims: List[ClaimContract]) -> str:
    policies = sorted((e for e in entities if e.kind == "Policy"), key=lambda e: e.name)
    lines = ["# Key Decisions\n"]
    if not policies:
        lines.append("_No architectural decisions extracted from documentation yet._\n")
        return "\n".join(lines)
    for e in policies:
        lines.append(f"## {e.name}\n")
        lines.append(f"Source: `{e.document}` ({e.repository})\n")
    return "\n".join(lines)


def _slugify(text: str) -> str:
    slug = "".join(c.lower() if c.isalnum() else "-" for c in text)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "untitled"
