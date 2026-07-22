"""MarkdownParser — parses Markdown files and extracts heading/code block counts."""
import re
from pathlib import Path
from typing import FrozenSet

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.parser.provider import (
    read_file, mime_for, make_document_id,
)

_HEADING_RE = re.compile(r"^#{1,6}\s", re.MULTILINE)
_FENCE_RE   = re.compile(r"^```", re.MULTILINE)


class MarkdownParser:
    parser_name: str = "markdown"
    supported_languages: FrozenSet[str] = frozenset({"markdown"})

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
        headings    = len(_HEADING_RE.findall(text))
        fence_marks = len(_FENCE_RE.findall(text))
        # Each fenced block uses two ``` markers; integer-divide to get block count
        code_blocks = fence_marks // 2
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
            metadata={"headings": headings, "code_blocks": code_blocks},
        )
