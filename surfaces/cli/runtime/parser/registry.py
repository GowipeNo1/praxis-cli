"""
ParserRegistry — maps language names to ParserProvider implementations.
Supports a designated default parser used as fallback for unregistered languages.
"""
from typing import Dict, List, Optional

from surfaces.cli.runtime.parser.parser import ParserProvider
from surfaces.cli.core.errors import ParserNotFoundError


class ParserRegistry:
    """
    Registry that maps language names to their parser providers.

    Resolution order:
        1. Exact match on registered language → that parser
        2. No match but a default is set → default parser
        3. No match and no default → ParserNotFoundError
    """

    def __init__(self) -> None:
        self._parsers: Dict[str, ParserProvider] = {}
        self._default: Optional[ParserProvider] = None

    def register(self, parser: ParserProvider, *, default: bool = False) -> None:
        """
        Register *parser* for all languages in its supported_languages set.
        Set *default=True* to use this parser as the catch-all fallback.
        Raises ValueError if a language is already registered to a different parser.
        """
        for lang in parser.supported_languages:
            if lang in self._parsers and self._parsers[lang].parser_name != parser.parser_name:
                raise ValueError(
                    f"Language \'{lang}\' is already registered to "
                    f"\'{self._parsers[lang].parser_name}\'. "
                    f"Unregister it first."
                )
            self._parsers[lang] = parser
        if default:
            self._default = parser

    def resolve(self, language: str) -> ParserProvider:
        """
        Return the parser for *language*.
        Falls back to the default parser if no exact match is found.
        Raises ParserNotFoundError if neither is available.
        """
        if language in self._parsers:
            return self._parsers[language]
        if self._default is not None:
            return self._default
        raise ParserNotFoundError(
            f"No parser registered for language \'{language}\' and no default is set."
        )

    def list(self) -> List[str]:
        """Return the sorted list of explicitly registered language names."""
        return sorted(self._parsers)

    def default(self) -> Optional[ParserProvider]:
        """Return the current default (fallback) parser, or None."""
        return self._default


def build_default_registry() -> ParserRegistry:
    """Create and return a registry populated with all built-in parsers."""
    from surfaces.cli.runtime.parser.parsers.text_parser import TextParser
    from surfaces.cli.runtime.parser.parsers.source_parser import SourceParser
    from surfaces.cli.runtime.parser.parsers.markdown_parser import MarkdownParser
    from surfaces.cli.runtime.parser.parsers.json_parser import JsonParser
    from surfaces.cli.runtime.parser.parsers.yaml_parser import YamlParser
    from surfaces.cli.runtime.parser.parsers.toml_parser import TomlParser

    registry = ParserRegistry()
    registry.register(TextParser(), default=True)
    registry.register(SourceParser())
    registry.register(MarkdownParser())
    registry.register(JsonParser())
    registry.register(YamlParser())
    registry.register(TomlParser())
    return registry
