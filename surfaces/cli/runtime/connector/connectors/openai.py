"""OpenAIConnector — OpenAI GPT adapter."""
from surfaces.cli.runtime.connector.base_connector import BaseConnector
from surfaces.cli.runtime.connector.formatters.openai import OpenAIFormatter


class OpenAIConnector(BaseConnector):
    connector_id = "openai"
    model = "gpt-4o"
    formatter = OpenAIFormatter()

    def _call_model(self, prompt: str, dry_run: bool) -> str:
        if dry_run:
            return (
                "[DRY RUN — OpenAI GPT-4o] I would process the structured context "
                "and return a concise, cited answer."
            )
        raise NotImplementedError(
            "Live OpenAI calls require the 'openai' package and OPENAI_API_KEY."
        )
