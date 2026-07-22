"""ClaudeConnector — Anthropic Claude adapter."""
from surfaces.cli.runtime.connector.base_connector import BaseConnector
from surfaces.cli.runtime.connector.formatters.claude import ClaudeFormatter


class ClaudeConnector(BaseConnector):
    connector_id = "claude"
    model = "claude-3-5-sonnet-20241022"
    formatter = ClaudeFormatter()

    def _call_model(self, prompt: str, dry_run: bool) -> str:
        if dry_run:
            return (
                "[DRY RUN — Claude] I would analyse the provided context and give a "
                "detailed, evidence-based answer referencing the knowledge, memory, "
                "and policy sections above."
            )
        # Live path: inject Anthropic SDK here (not imported unless dry_run=False)
        raise NotImplementedError(
            "Live Claude calls require the 'anthropic' package and ANTHROPIC_API_KEY."
        )
