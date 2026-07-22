"""OpenAIFormatter — formats ContextPackage for OpenAI chat completions API."""
from __future__ import annotations
from surfaces.cli.runtime.connector.formatter import PromptFormatter


class OpenAIFormatter(PromptFormatter):
    model_id = "openai"

    def format_system(self) -> str:
        return (
            "You are a knowledgeable assistant. Use the provided context to answer "
            "questions accurately. Cite sources when possible."
        )

    def format(self, package) -> str:
        parts = [f"**Question:** {package.query.question}\n"]

        if package.knowledge:
            parts.append("### Knowledge")
            parts.extend(self._knowledge_lines(package))

        if package.memory:
            parts.append("### Recent Activity")
            parts.extend(self._memory_lines(package))

        if package.policies:
            parts.append("### Policy State")
            parts.extend(self._policy_lines(package))

        if package.events:
            parts.append("### Recent Events")
            parts.extend(self._event_lines(package))

        meta = package.metadata
        if meta and meta.sources_consulted:
            parts.append(
                f"\n*Context from: {', '.join(meta.sources_consulted)} "
                f"({meta.build_duration_ms}ms)*"
            )

        return "\n".join(parts)
