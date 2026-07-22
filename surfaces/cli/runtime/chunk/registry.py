"""
ChunkRegistry — maps language names to ChunkProvider implementations.
Includes a default catch-all fallback provider (TextChunker).
"""
from typing import Dict, List, Optional

from surfaces.cli.runtime.chunk.provider import ChunkProvider
from surfaces.cli.core.errors import ChunkerNotFoundError


class ChunkRegistry:
    def __init__(self) -> None:
        self._chunkers: Dict[str, ChunkProvider] = {}
        self._default: Optional[ChunkProvider] = None

    def register(self, chunker: ChunkProvider, *, default: bool = False) -> None:
        """Register a chunker for all its supported languages."""
        for lang in chunker.supported_languages:
            if lang in self._chunkers and self._chunkers[lang].chunker_name != chunker.chunker_name:
                raise ValueError(
                    f"Language \'{lang}\' is already registered to chunker "
                    f"\'{self._chunkers[lang].chunker_name}\'."
                )
            self._chunkers[lang] = chunker
        if default:
            self._default = chunker

    def resolve(self, language: str) -> ChunkProvider:
        """Resolve a chunker for *language*, falling back to default if available."""
        if language in self._chunkers:
            return self._chunkers[language]
        if self._default is not None:
            return self._default
        raise ChunkerNotFoundError(
            f"No chunker registered for language \'{language}\' and no default is set."
        )

    def list(self) -> List[str]:
        """Return all registered language names."""
        return sorted(self._chunkers)

    def default(self) -> Optional[ChunkProvider]:
        return self._default


def build_default_registry() -> ChunkRegistry:
    """Create a registry loaded with all standard built-in chunkers."""
    from surfaces.cli.runtime.chunk.providers.text import TextChunker
    from surfaces.cli.runtime.chunk.providers.markdown import MarkdownChunker
    from surfaces.cli.runtime.chunk.providers.source import SourceChunker
    from surfaces.cli.runtime.chunk.providers.json import JsonChunker
    from surfaces.cli.runtime.chunk.providers.yaml import YamlChunker

    registry = ChunkRegistry()
    registry.register(TextChunker(), default=True)
    registry.register(MarkdownChunker())
    registry.register(SourceChunker())
    registry.register(JsonChunker())
    registry.register(YamlChunker())
    return registry
