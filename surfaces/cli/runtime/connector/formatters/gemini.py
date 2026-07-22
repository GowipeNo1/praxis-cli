"""GeminiFormatter — formats ContextPackage for Google Gemini."""
from __future__ import annotations
from surfaces.cli.runtime.connector.formatter import PromptFormatter


class GeminiFormatter(PromptFormatter):
    model_id = "gemini"

    def format_system(self) -> str:
        return "You are a helpful, accurate assistant. Use the structured context below."

    def format(self, package) -> str:
        parts = [f"QUESTION: {package.query.question}\n"]

        if package.knowledge:
            parts.append("KNOWLEDGE:")
            parts.extend(self._knowledge_lines(package))

        if package.memory:
            parts.append("\nACTIVITY HISTORY:")
            parts.extend(self._memory_lines(package))

        if package.policies:
            parts.append("\nPOLICY STATE:")
            parts.extend(self._policy_lines(package))

        if package.events:
            parts.append("\nRECENT EVENTS:")
            parts.extend(self._event_lines(package))

        meta = package.metadata
        if meta and meta.sources_consulted:
            parts.append(f"\n[Context: {', '.join(meta.sources_consulted)}]")

        return "\n".join(parts)
