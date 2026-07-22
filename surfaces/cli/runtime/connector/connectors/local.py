"""LocalConnector — local model adapter (Ollama, llama.cpp, LM Studio).

This is the primary test-safe connector. dry_run=True always works.
"""
from surfaces.cli.runtime.connector.base_connector import BaseConnector
from surfaces.cli.runtime.connector.formatters.local import LocalFormatter


class LocalConnector(BaseConnector):
    connector_id = "local"
    model = "llama3"
    formatter = LocalFormatter()

    def __init__(self, model: str = "llama3", base_url: str = "http://localhost:11434"):
        self.model = model
        self._base_url = base_url
        self.formatter = LocalFormatter()

    def _call_model(self, prompt: str, dry_run: bool) -> str:
        if dry_run:
            return (
                f"[DRY RUN — Local/{self.model}] I would send this prompt to the "
                f"local model at {self._base_url} and return its response."
            )
        raise NotImplementedError(
            f"Live local calls require a running Ollama/llama.cpp instance at {self._base_url}."
        )
