"""ResponseParser — extracts structured content from raw AI text.

All extraction is deterministic string matching.
No AI inference is used inside the parser.
"""
from __future__ import annotations
import re
from typing import Any, Dict, List, TYPE_CHECKING

from surfaces.cli.runtime.response.contracts.ai_response import Citation, ResponseAction

if TYPE_CHECKING:
    pass

# ── Citation extraction ────────────────────────────────────────────────────────
# We scan the raw text for terms that appear in context sections and produce
# a Citation pointing back to that source.
_CITE_SOURCES = ["knowledge", "memory", "policy", "workflow", "event"]

# ── Action patterns ────────────────────────────────────────────────────────────
_ACTION_PATTERNS = [
    # remember / save / record
    (re.compile(r"(?i)\b(save|remember|record|store) this\b"), "remember"),
    (re.compile(r"(?i)\bsave (this|the) (decision|note|fact|finding)\b"), "remember"),
    # trigger workflow
    (re.compile(r"(?i)\b(run|trigger|start|execute) (workflow|pipeline)\b"), "trigger_workflow"),
    # policy evaluation
    (re.compile(r"(?i)(violates?|breach|violat(ing|ion)) (a |the )?(policy|rule)\b"), "evaluate_policy"),
    (re.compile(r"(?i)policy (breach|violation|fail)"), "evaluate_policy"),
]

# ── Structured data: simple key: value pairs ──────────────────────────────────
_KV_PATTERN = re.compile(r"(?m)^\*{0,2}([A-Za-z ]{2,30})\*{0,2}\s*:\s*(.+)$")


class ResponseParser:
    def clean_answer(self, raw_text: str) -> str:
        """Remove dry-run prefixes and normalize whitespace."""
        text = raw_text.strip()
        # Strip dry-run banner if present
        if text.startswith("[DRY RUN"):
            idx = text.find("]")
            if idx != -1:
                text = text[idx + 1:].strip()
        # Collapse multiple blank lines
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def parse_citations(
        self, raw_text: str, context_package: Any
    ) -> List[Citation]:
        """Produce Citation objects for context terms that appear in the answer."""
        citations: List[Citation] = []
        text_lower = raw_text.lower()

        # Knowledge citations: scan for file-path-like terms
        for item in getattr(context_package, "knowledge", []):
            content = str(item.get("content", item.get("text", "")))
            # Extract first significant noun phrase (first 6 words)
            words = [w for w in content.split()[:8] if len(w) > 3]
            for word in words:
                if word.lower() in text_lower:
                    citations.append(Citation(
                        source="knowledge",
                        reference=item.get("path", "unknown"),
                        excerpt=content[:120],
                    ))
                    break

        # Memory citations
        for rec in getattr(context_package, "memory", []):
            src = rec.get("source", "")
            if src and src.lower() in text_lower:
                citations.append(Citation(
                    source="memory",
                    reference=rec.get("record_id", rec.get("id", src)),
                    excerpt=f"[{rec.get('memory_type', '')}] {src}",
                ))

        # Policy citations
        for pol in getattr(context_package, "policies", []):
            pid = pol.get("policy_id", pol.get("id", ""))
            if pid and pid.lower() in text_lower:
                citations.append(Citation(
                    source="policy",
                    reference=pid,
                    excerpt=f"policy:{pid} passed={pol.get('passed', True)}",
                ))

        # Deduplicate by reference
        seen = set()
        unique: List[Citation] = []
        for c in citations:
            if c.reference not in seen:
                seen.add(c.reference)
                unique.append(c)
        return unique

    def parse_actions(self, raw_text: str) -> List[ResponseAction]:
        """Detect OS action intents in the raw text."""
        actions: List[ResponseAction] = []
        seen_types: set = set()
        for pattern, action_type in _ACTION_PATTERNS:
            if pattern.search(raw_text) and action_type not in seen_types:
                actions.append(ResponseAction(
                    action_type=action_type,
                    payload={"trigger_text": pattern.search(raw_text).group(0)[:80]},
                ))
                seen_types.add(action_type)
        return actions

    def parse_structured(self, raw_text: str) -> Dict[str, Any]:
        """Extract simple key: value pairs from the text."""
        data: Dict[str, Any] = {}
        for m in _KV_PATTERN.finditer(raw_text):
            key = m.group(1).strip().lower().replace(" ", "_")
            val = m.group(2).strip()
            if key and val and len(key) < 30:
                data[key] = val
        return data
