"""
TomlParser — parses TOML files and extracts section (table) count.
Uses tomllib from the standard library (Python >= 3.11).
"""
from pathlib import Path
from typing import FrozenSet

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.parser.provider import (
    read_file, mime_for, make_document_id,
)

try:
    import tomllib as _tomllib
except ImportError:
    try:
        import tomli as _tomllib  # type: ignore[no-redef]
    except ImportError:
        _tomllib = None  # type: ignore[assignment]


def _count_toml_sections(text: str) -> int:
    if _tomllib is not None:
        try:
            data = _tomllib.loads(text)
            # Count first-level dict values that are themselves dicts (TOML tables)
            return sum(1 for v in data.values() if isinstance(v, dict))
        except Exception:
            pass
    # Heuristic fallback: count lines like [section] (not [[array]])
    return sum(
        1 for line in text.splitlines()
        if line.strip().startswith("[") and not line.strip().startswith("[[")
    )


class TomlParser:
    parser_name: str = "toml"
    supported_languages: FrozenSet[str] = frozenset({"toml"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def parse(
        self,
        path: Path,
        file_contract: FileContract,
        workspace: str,
        repository: str,
    ) -> DocumentContract:
        text, encoding = read_file(path)
        sections = _count_toml_sections(text)
        return DocumentContract(
            id=make_document_id(workspace, repository, file_contract.path),
            workspace=workspace,
            repository=repository,
            path=file_contract.path,
            language=file_contract.language,
            mime_type=mime_for(file_contract.language),
            parser=self.parser_name,
            encoding=encoding,
            checksum=file_contract.sha256,
            size=file_contract.size,
            modified_at=file_contract.modified_at,
            text=text,
            metadata={"sections": sections},
        )
