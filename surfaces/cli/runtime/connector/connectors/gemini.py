"""GeminiConnector — Google Gemini adapter."""
from surfaces.cli.runtime.connector.base_connector import BaseConnector
from surfaces.cli.runtime.connector.formatters.gemini import GeminiFormatter


class GeminiConnector(BaseConnector):
    connector_id = "gemini"
    model = "gemini-2.0-flash"
    formatter = GeminiFormatter()

    def _call_model(self, prompt: str, dry_run: bool) -> str:
        if dry_run:
            return (
                "[DRY RUN — Gemini] I would process the structured context and "
                "deliver a grounded, factual response."
            )
        raise NotImplementedError(
            "Live Gemini calls require the 'google-generativeai' package and GEMINI_API_KEY."
        )
