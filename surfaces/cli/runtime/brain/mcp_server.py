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
from pathlib import Path
from typing import Any, Dict, List, Optional

from surfaces.cli.runtime.brain.artifact import LoadedBrain
from surfaces.cli.runtime.contracts.brain_manifest_contract import BRAIN_FORMAT_VERSION

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "praxis-company-brain"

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

    def _search(self, query: str, limit: int) -> Dict:
        terms = [t for t in query.lower().split() if t]
        scored = []
        for c in self._brain.claims:
            text = f"{c.subject} {c.predicate} {c.object} {c.metadata.get('human_readable', '')}".lower()
            score = sum(text.count(t) for t in terms) if terms else 0
            if score > 0:
                scored.append((score, c))
        scored.sort(key=lambda pair: -pair[0])
        return {"results": [self._claim_view(c) for _, c in scored[:limit]]}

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
