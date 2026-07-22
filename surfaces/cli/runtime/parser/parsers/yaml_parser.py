"""
YamlParser — parses YAML files and extracts approximate top-level key count.
Uses PyYAML when available; falls back to a heuristic key counter otherwise.
"""
from pathlib import Path
from typing import FrozenSet

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.parser.provider import (
    read_file, mime_for, make_document_id,
)

try:
    import yaml as _yaml
    def _count_yaml_keys(text: str) -> int:
        try:
            data = _yaml.safe_load(text)
            return len(data) if isinstance(data, dict) else 0
        except Exception:
            return 0
except ImportError:
    def _count_yaml_keys(text: str) -> int:  # type: ignore[misc]
        """Heuristic: count non-indented, non-comment lines that contain \':\'."""
        count = 0
        for line in text.splitlines():
            if line and not line[0].isspace() and ":" in line and not line.startswith("#"):
                count += 1
        return count


class YamlParser:
    parser_name: str = "yaml"
    supported_languages: FrozenSet[str] = frozenset({"yaml"})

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
        keys = _count_yaml_keys(text)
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
            metadata={"keys": keys},
        )
