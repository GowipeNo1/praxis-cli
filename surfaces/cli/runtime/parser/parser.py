"""
ParserProvider — Protocol that every parser must satisfy.
Parsers read files and produce DocumentContracts. They must not chunk,
tokenise, embed, or infer meaning from content.
"""
from pathlib import Path
from typing import Protocol, FrozenSet, runtime_checkable

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.file_contract import FileContract


@runtime_checkable
class ParserProvider(Protocol):
    """Structural protocol — no inheritance required."""
    parser_name: str
    supported_languages: FrozenSet[str]

    def supports(self, language: str) -> bool:
        """Return True if this parser handles *language*."""
        ...

    def parse(
        self,
        path: Path,
        file_contract: FileContract,
        workspace: str,
        repository: str,
    ) -> DocumentContract:
        """
        Read *path* and produce a fully populated DocumentContract.
        May raise ParserError or EncodingError; callers must handle these.
        """
        ...
