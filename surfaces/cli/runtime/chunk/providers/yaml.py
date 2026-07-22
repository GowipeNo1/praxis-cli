"""YAMLChunker — splits YAML files by top-level keys."""
from typing import FrozenSet, List

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.chunk.strategy import make_chunk_id, sha256_text, line_range_of

try:
    import yaml as _yaml
except ImportError:
    _yaml = None


class YamlChunker:
    chunker_name: str = "yaml"
    supported_languages: FrozenSet[str] = frozenset({"yaml"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def chunk(self, doc: DocumentContract) -> List[ChunkContract]:
        text = doc.text
        if not text.strip():
            return []

        # Heuristic: split by lines starting with non-indented alphanumeric key names followed by ':'
        lines = text.splitlines()
        chunks = []
        idx = 0
        
        current_chunk_lines = []
        start_line = 1
        current_key = "Preamble"

        for i, line in enumerate(lines):
            line_num = i + 1
            # Check if line is a top-level key: non-space start, not a comment, and contains ':'
            is_top_key = (
                line and 
                not line[0].isspace() and 
                not line.startswith("#") and 
                not line.startswith("---") and
                not line.startswith("...") and
                ":" in line
            )
            
            if is_top_key:
                if current_chunk_lines:
                    # Flush current chunk
                    chunk_text = "\n".join(current_chunk_lines).strip()
                    if chunk_text:
                        chunks.append(ChunkContract(
                            id=make_chunk_id(doc.id, idx),
                            document_id=doc.id,
                            workspace=doc.workspace,
                            repository=doc.repository,
                            path=doc.path,
                            language=doc.language,
                            index=idx,
                            start_line=start_line,
                            end_line=line_num - 1,
                            checksum=sha256_text(chunk_text),
                            text=chunk_text,
                            metadata={"strategy": "yaml_key", "key": current_key},
                        ))
                        idx += 1
                current_chunk_lines = []
                start_line = line_num
                current_key = line.split(":", 1)[0].strip()

            current_chunk_lines.append(line)

        # Flush final chunk
        if current_chunk_lines:
            chunk_text = "\n".join(current_chunk_lines).strip()
            if chunk_text:
                chunks.append(ChunkContract(
                    id=make_chunk_id(doc.id, idx),
                    document_id=doc.id,
                    workspace=doc.workspace,
                    repository=doc.repository,
                    path=doc.path,
                    language=doc.language,
                    index=idx,
                    start_line=start_line,
                    end_line=len(lines),
                    checksum=sha256_text(chunk_text),
                    text=chunk_text,
                    metadata={"strategy": "yaml_key", "key": current_key},
                ))

        return chunks
