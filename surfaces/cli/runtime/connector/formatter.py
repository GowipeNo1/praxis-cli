"""PromptFormatter — protocol every model-specific formatter must implement.

Design principle: formatters know nothing about retrieval.
They only know how to turn a ContextPackage into a string a model understands.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from surfaces.cli.runtime.context.contracts.context_package import ContextPackage


class PromptFormatter:
    """Abstract base formatter.  Subclass and implement format() + format_system()."""
    model_id: str = "base"

    def format(self, package: "ContextPackage") -> str:
        """Transform a ContextPackage into a model-ready prompt string."""
        raise NotImplementedError

    def format_system(self) -> str:
        """Return the system / instruction preamble for this model family."""
        raise NotImplementedError

    # ── shared helpers ────────────────────────────────────────────────────────
    @staticmethod
    def _knowledge_lines(package: "ContextPackage") -> list:
        lines = []
        for i, item in enumerate(package.knowledge, 1):
            text = item.get("content", item.get("text", str(item)))[:400]
            score = item.get("score", None)
            suffix = f" [score={score:.3f}]" if isinstance(score, float) else ""
            lines.append(f"{i}. {text}{suffix}")
        return lines

    @staticmethod
    def _memory_lines(package: "ContextPackage") -> list:
        lines = []
        for rec in package.memory[:10]:
            ts = rec.get("timestamp", "")[:19]
            mtype = rec.get("memory_type", "")
            source = rec.get("source", "")
            lines.append(f"- [{mtype}] {source} @ {ts}")
        return lines

    @staticmethod
    def _policy_lines(package: "ContextPackage") -> list:
        lines = []
        for p in package.policies:
            pid = p.get("policy_id", p.get("id", "?"))
            passed = p.get("passed", True)
            viols = p.get("violations", 0)
            status = "PASS" if passed else f"FAIL ({viols} violations)"
            lines.append(f"- {pid}: {status}")
        return lines

    @staticmethod
    def _event_lines(package: "ContextPackage") -> list:
        lines = []
        for e in package.events[:5]:
            ts = e.get("timestamp", "")[:19]
            etype = e.get("type", "")
            src = e.get("source", "")
            lines.append(f"- [{etype}] {src} @ {ts}")
        return lines
