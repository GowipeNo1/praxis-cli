"""SourceParser — handles all compiled and interpreted source code languages."""
from pathlib import Path
from typing import FrozenSet

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.parser.provider import (
    read_file, mime_for, make_document_id,
)


class SourceParser:
    parser_name: str = "source"
    supported_languages: FrozenSet[str] = frozenset({
        "python", "typescript", "tsx", "javascript", "jsx",
        "go", "rust", "java", "kotlin", "cpp", "c", "csharp", "sql",
    })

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
        lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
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
            metadata={"lines": lines},
        )
