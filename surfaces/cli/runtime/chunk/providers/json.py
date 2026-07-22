"""JSONChunker — splits JSON files by top-level keys or objects."""
import json
from typing import FrozenSet, List

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.chunk.strategy import make_chunk_id, sha256_text, line_range_of


class JsonChunker:
    chunker_name: str = "json"
    supported_languages: FrozenSet[str] = frozenset({"json"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def chunk(self, doc: DocumentContract) -> List[ChunkContract]:
        text = doc.text
        if not text.strip():
            return []

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # Fallback to plain text if malformed
            return self._text_fallback(doc)

        chunks = []
        idx = 0

        if isinstance(data, dict):
            # Dict: Chunk by key-value pairs
            for k, v in data.items():
                chunk_val = json.dumps({k: v}, indent=2)
                # Find substring start/end positions in original text to resolve line range
                search_key = f'"{k}":'
                start_pos = text.find(search_key)
                if start_pos == -1:
                    start_pos = 0
                    end_pos = len(text)
                else:
                    # Search end position by formatting value or using a rough estimate
                    end_pos = start_pos + len(search_key) + len(json.dumps(v)) + 20
                    if end_pos > len(text):
                        end_pos = len(text)

                s_line, e_line = line_range_of(text, start_pos, end_pos)
                
                chunks.append(ChunkContract(
                    id=make_chunk_id(doc.id, idx),
                    document_id=doc.id,
                    workspace=doc.workspace,
                    repository=doc.repository,
                    path=doc.path,
                    language=doc.language,
                    index=idx,
                    start_line=s_line,
                    end_line=e_line,
                    checksum=sha256_text(chunk_val),
                    text=chunk_val,
                    metadata={"strategy": "json_key", "key": k},
                ))
                idx += 1

        elif isinstance(data, list):
            # List: Chunk by individual items
            for i, item in enumerate(data):
                chunk_val = json.dumps(item, indent=2)
                # Estimate item positions
                start_pos = text.find(json.dumps(item)[:20])
                if start_pos == -1:
                    start_pos = 0
                    end_pos = len(text)
                else:
                    end_pos = start_pos + len(chunk_val) + 10
                    if end_pos > len(text):
                        end_pos = len(text)

                s_line, e_line = line_range_of(text, start_pos, end_pos)
                
                chunks.append(ChunkContract(
                    id=make_chunk_id(doc.id, idx),
                    document_id=doc.id,
                    workspace=doc.workspace,
                    repository=doc.repository,
                    path=doc.path,
                    language=doc.language,
                    index=idx,
                    start_line=s_line,
                    end_line=e_line,
                    checksum=sha256_text(chunk_val),
                    text=chunk_val,
                    metadata={"strategy": "json_list_index", "index": i},
                ))
                idx += 1
        else:
            # Primitive top-level: single chunk
            s_line, e_line = line_range_of(text, 0, len(text))
            chunks.append(ChunkContract(
                id=make_chunk_id(doc.id, 0),
                document_id=doc.id,
                workspace=doc.workspace,
                repository=doc.repository,
                path=doc.path,
                language=doc.language,
                index=0,
                start_line=s_line,
                end_line=e_line,
                checksum=sha256_text(text.strip()),
                text=text.strip(),
                metadata={"strategy": "json_primitive"},
            ))

        return chunks

    def _text_fallback(self, doc: DocumentContract) -> List[ChunkContract]:
        from surfaces.cli.runtime.chunk.providers.text import TextChunker
        return TextChunker().chunk(doc)
