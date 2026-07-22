"""
ChunkProvider — Protocol for chunk generators.
Every chunker implementation must satisfy this protocol.
"""
from typing import Protocol, FrozenSet, List, runtime_checkable

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract


@runtime_checkable
class ChunkProvider(Protocol):
    chunker_name: str
    supported_languages: FrozenSet[str]

    def supports(self, language: str) -> bool:
        """Return True if this chunker supports the given language."""
        ...

    def chunk(self, doc: DocumentContract) -> List[ChunkContract]:
        """
        Split a DocumentContract into a list of ChunkContracts.
        Must be completely deterministic.
        """
        ...
