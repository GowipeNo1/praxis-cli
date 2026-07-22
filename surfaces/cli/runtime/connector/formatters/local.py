"""LocalFormatter — plain-text formatter for local models (Ollama, llama.cpp, LM Studio).

No special structure — just headings and bullet points.
"""
from __future__ import annotations
from surfaces.cli.runtime.connector.formatter import PromptFormatter


class LocalFormatter(PromptFormatter):
    model_id = "local"

    def format_system(self) -> str:
        return "You are a helpful assistant. Answer based on the context provided below."

    def format(self, package) -> str:
        parts = [f"Question: {package.query.question}\n"]
        parts.append("Context:")

        if package.knowledge:
            parts.append("\nKnowledge:")
            parts.extend(self._knowledge_lines(package))

        if package.memory:
            parts.append("\nRecent activity:")
            parts.extend(self._memory_lines(package))

        if package.policies:
            parts.append("\nPolicies:")
            parts.extend(self._policy_lines(package))

        if package.events:
            parts.append("\nEvents:")
            parts.extend(self._event_lines(package))

        return "\n".join(parts)
