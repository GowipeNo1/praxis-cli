"""ClaudeFormatter — formats ContextPackage for Anthropic Claude.

Uses XML-style tags which Claude is specifically trained to attend to.
"""
from __future__ import annotations
from surfaces.cli.runtime.connector.formatter import PromptFormatter


class ClaudeFormatter(PromptFormatter):
    model_id = "claude"

    def format_system(self) -> str:
        return (
            "You are a precise, evidence-based assistant with access to a structured "
            "knowledge context. Cite evidence from the context when answering. "
            "If the context does not contain enough information, say so clearly."
        )

    def format(self, package) -> str:
        parts = [f"<question>{package.query.question}</question>\n"]

        if package.knowledge:
            lines = self._knowledge_lines(package)
            parts.append("<knowledge>\n" + "\n".join(lines) + "\n</knowledge>")

        if package.memory:
            lines = self._memory_lines(package)
            parts.append("<memory>\n" + "\n".join(lines) + "\n</memory>")

        if package.policies:
            lines = self._policy_lines(package)
            parts.append("<policies>\n" + "\n".join(lines) + "\n</policies>")

        if package.events:
            lines = self._event_lines(package)
            parts.append("<events>\n" + "\n".join(lines) + "\n</events>")

        meta = package.metadata
        if meta:
            parts.append(
                f"<context_meta sources=\"{','.join(meta.sources_consulted)}\" "
                f"duration_ms=\"{meta.build_duration_ms}\"/>"
            )

        return "\n\n".join(parts)
