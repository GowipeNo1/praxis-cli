"""JsonParser — parses JSON files and extracts top-level key count."""
import json
from pathlib import Path
from typing import FrozenSet

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.parser.provider import (
    read_file, mime_for, make_document_id,
)


def _count_top_level_keys(text: str) -> int:
    try:
        data = json.loads(text)
        return len(data) if isinstance(data, (dict, list)) else 0
    except json.JSONDecodeError:
        return 0


class JsonParser:
    parser_name: str = "json"
    supported_languages: FrozenSet[str] = frozenset({"json"})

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
        top_level_keys = _count_top_level_keys(text)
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
            metadata={"top_level_keys": top_level_keys},
        )
