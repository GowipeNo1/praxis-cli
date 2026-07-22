"""
ChunkCompilerRegistry — registers language-specific CompilerProviders.
Includes a default TextCompiler fallback.
"""
from typing import Dict, List, Optional

from surfaces.cli.runtime.compiler.compiler import CompilerProvider
from surfaces.cli.core.errors import CompilerNotFoundError


class ChunkCompilerRegistry:
    def __init__(self) -> None:
        self._compilers: Dict[str, CompilerProvider] = {}
        self._default: Optional[CompilerProvider] = None

    def register(self, compiler: CompilerProvider, *, default: bool = False) -> None:
        """Register a compiler provider."""
        for lang in compiler.supported_languages:
            if lang in self._compilers and self._compilers[lang].compiler_name != compiler.compiler_name:
                raise ValueError(
                    f"Language \'{lang}\' is already registered to compiler "
                    f"\'{self._compilers[lang].compiler_name}\'."
                )
            self._compilers[lang] = compiler
        if default:
            self._default = compiler

    def resolve(self, language: str) -> CompilerProvider:
        """Resolve compiler by language, falling back to default."""
        if language in self._compilers:
            return self._compilers[language]
        if self._default is not None:
            return self._default
        raise CompilerNotFoundError(
            f"No compiler registered for language \'{language}\' and no default is set."
        )

    def list(self) -> List[str]:
        return sorted(self._compilers)

    def default(self) -> Optional[CompilerProvider]:
        return self._default


def build_default_registry() -> ChunkCompilerRegistry:
    """Return a registry loaded with all standard compiler providers."""
    from surfaces.cli.runtime.compiler.providers.text import TextCompiler
    from surfaces.cli.runtime.compiler.providers.markdown import MarkdownCompiler
    from surfaces.cli.runtime.compiler.providers.source import SourceCompiler
    from surfaces.cli.runtime.compiler.providers.json import JsonCompiler
    from surfaces.cli.runtime.compiler.providers.yaml import YamlCompiler

    registry = ChunkCompilerRegistry()
    registry.register(TextCompiler(), default=True)
    registry.register(MarkdownCompiler())
    registry.register(SourceCompiler())
    registry.register(JsonCompiler())
    registry.register(YamlCompiler())
    return registry
