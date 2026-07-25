"""BrainMCPServer — serves a loaded brain artifact over the MCP tool-call protocol.

Zero-key by design: every tool is keyword/graph-based, not LLM-based, so
`praxis mcp` works with no API key configured (LLM-enriched querying is a
future upgrade layered on top, never a prerequisite).

`handle_request`/`list_tools`/`call_tool` are pure functions of a `LoadedBrain`
— testable directly without spawning a subprocess. `commands/mcp.py` is the
thin stdio-framing wrapper (newline-delimited JSON-RPC, matching the existing
`core/company_brain/mcp/praxis_mcp.py` wire protocol so Claude Code's client
needs no changes).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from surfaces.cli.runtime.brain.artifact import LoadedBrain
from surfaces.cli.runtime.contracts.brain_manifest_contract import BRAIN_FORMAT_VERSION

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "praxis-company-brain"

# Function words are dropped before scoring so they cannot out-vote the terms
# that actually distinguish one claim from another — the same rule the kernel's
# FTS path applies. Without this, any question containing "what/is/the" scores
# against nearly every claim, so an absent topic returns a page of incidental
# matches instead of an honest "no evidence" (ADR-0010 §5). Every deontic word
# (must, required, approval, ...) is deliberately kept — that is the signal
# governance claims are ranked on.
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for",
    "from", "how", "in", "is", "it", "its", "of", "on", "or", "that", "the",
    "this", "to", "was", "were", "what", "when", "where", "which", "who",
    "why", "will", "with",
})

_TOOLS = [
    {
        "name": "search",
        "description": "Keyword search over the compiled brain's claims (facts with evidence).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "ask",
        "description": "Ask a question; answered from claims already in the compiled brain, with evidence.",
        "inputSchema": {
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
        },
    },
    {
        "name": "graph",
        "description": "Look up an entity and its relationships in the compiled brain's knowledge graph.",
        "inputSchema": {
            "type": "object",
            "properties": {"entity": {"type": "string"}},
            "required": ["entity"],
        },
    },
    {
        "name": "skills",
        "description": "List or read rendered skill files (evidence-cited organizational summaries).",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Skill filename; omit to list all."}},
        },
    },
]


class BrainMCPServer:
    def __init__(self, brain: LoadedBrain):
        self._brain = brain

    # ── MCP tool surface ─────────────────────────────────────────────────────

    def list_tools(self) -> List[Dict]:
        return _TOOLS

    def call_tool(self, name: str, arguments: Dict) -> Any:
        if name == "search":
            return self._search(arguments.get("query", ""), int(arguments.get("limit", 10)))
        if name == "ask":
            return self._ask(arguments.get("question", ""))
        if name == "graph":
            return self._graph(arguments.get("entity", ""))
        if name == "skills":
            return self._skills(arguments.get("name"))
        raise KeyError(f"Unknown tool: {name}")

    @staticmethod
    def query_terms(query: str) -> List[str]:
        """Content terms of a question, ranked-on. Split on non-word characters
        (not `.split()`) so a hyphenated compound like 'sync-tool' becomes two
        independent terms, then drop function words. Falls back to the raw
        tokens if the question is nothing but function words."""
        tokens = re.findall(r"\w+", query.lower())
        return [t for t in tokens if t not in _STOPWORDS] or tokens

    def _search(self, query: str, limit: int) -> Dict:
        texts = [
            (c, f"{c.subject} {c.predicate} {c.object} {c.metadata.get('human_readable', '')}".lower())
            for c in self._brain.claims
        ]
        terms = self._discriminating_terms(self.query_terms(query), texts)

        scored = []
        for c, text in texts:
            score = sum(text.count(t) for t in terms) if terms else 0
            if score > 0:
                scored.append((score, c))
        scored.sort(key=lambda pair: -pair[0])
        return {"results": [self._claim_view(c) for _, c in scored[:limit]]}

    @staticmethod
    def _discriminating_terms(terms: List[str], texts: List[tuple]) -> List[str]:
        """Drop query terms carried by most of the corpus — they distinguish nothing.

        The fixed `_STOPWORDS` list cannot do this job: the words that flood a
        *governance* corpus are the deontic ones ("must", "required", "approval"),
        and those are precisely the terms that must stay searchable in a corpus
        where they are rare. So the corpus decides, not a vocabulary. Without it,
        every question containing "must" matches every rule in the brain, and an
        absent topic gets a confident wrong claim instead of an honest refusal.

        This is document-frequency filtering, not weighting: the scorer is a raw
        term count with no IDF, so a term present everywhere adds the same amount
        everywhere and can only add noise.
        """
        n = len(texts)
        if not n:
            return terms
        # ponytail: majority cut-off, no tuning knob. Swap in bm25/IDF if ranking
        # order (not just membership) starts to mislead on a real partner corpus.
        return [t for t in terms if sum(1 for _, txt in texts if t in txt) * 2 <= n]

    def _ask(self, question: str) -> Dict:
        found = self._search(question, limit=5)["results"]
        if not found:
            return {
                "answer": "The compiled brain has no claims matching this question.",
                "evidence": [],
            }
        answer = " ".join(r["statement"] for r in found)
        return {"answer": answer, "evidence": found}

    def _graph(self, entity: str) -> Dict:
        needle = entity.lower()
        matches = [e for e in self._brain.entities if needle in e.name.lower()]
        ids = {e.id for e in matches}
        rels = [
            {"source": r.source, "target": r.target, "type": r.type}
            for r in self._brain.relationships
            if r.source in ids or r.target in ids
        ]
        return {
            "entities": [{"id": e.id, "name": e.name, "kind": e.kind} for e in matches],
            "relationships": rels,
        }

    def _skills(self, name: Optional[str]) -> Dict:
        skills_dir = self._brain.brain_dir / "skills"
        if not skills_dir.exists():
            return {"files": []}
        if name:
            target = skills_dir / name
            if not target.exists() or target.parent != skills_dir:
                raise FileNotFoundError(f"No such skill file: {name}")
            content = target.read_text(encoding="utf-8")
            self._record_skill_read(name)  # executions/week meter (G6a)
            return {"name": name, "content": content}
        return {"files": sorted(p.name for p in skills_dir.glob("*.md"))}

    def _record_skill_read(self, name: str) -> None:
        """Append a timestamped read of a certified skill — the executions/week
        meter. An agent reading a certified skill IS an execution. Fail-open:
        metering must never break serving."""
        try:
            import datetime
            import json as _json
            meter = self._brain.brain_dir.parent / "skill_reads.jsonl"
            rec = {"skill": name, "at": datetime.datetime.now().isoformat(timespec="seconds")}
            with meter.open("a", encoding="utf-8") as fh:
                fh.write(_json.dumps(rec) + "\n")
            # Local-only telemetry counter (ADR-0008); honours the opt-out, never transmitted.
            from surfaces.cli.services.telemetry_service import TelemetryService
            TelemetryService().record_event("skill_read")
        except Exception:
            pass

    @staticmethod
    def _claim_view(c) -> Dict:
        return {
            "subject": c.subject,
            "predicate": c.predicate,
            "object": c.object,
            "confidence": c.confidence,
            "statement": c.metadata.get("human_readable", f"{c.subject} {c.predicate} {c.object}"),
            "source": c.metadata.get("source", "compiler"),
            # A claim served without its permalink is an uncited citation — the
            # agent over MCP gets the same evidence link the CLI prints (ADR-0010 §6).
            "evidence_url": c.metadata.get("evidence_url", ""),
        }

    # ── JSON-RPC 2.0 framing ─────────────────────────────────────────────────

    def handle_request(self, request: Dict) -> Optional[Dict]:
        """Return a JSON-RPC response dict, or None for notifications (no reply)."""
        method = request.get("method")
        req_id = request.get("id")

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": SERVER_NAME, "version": BRAIN_FORMAT_VERSION},
                },
                "id": req_id,
            }
        if method in ("notifications/initialized", "notifications/cancelled"):
            return None
        if method == "tools/list":
            return {"jsonrpc": "2.0", "result": {"tools": self.list_tools()}, "id": req_id}
        if method == "tools/call":
            params = request.get("params", {}) or {}
            try:
                result_data = self.call_tool(params.get("name"), params.get("arguments", {}) or {})
                return {
                    "jsonrpc": "2.0",
                    "result": {"content": [{"type": "text", "text": json.dumps(result_data, indent=2)}]},
                    "id": req_id,
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "error": {"code": -32603, "message": f"Tool call failed: {exc}"},
                    "id": req_id,
                }
        return {
            "jsonrpc": "2.0",
            "error": {"code": -32601, "message": f"Method not found: {method}"},
            "id": req_id,
        }
