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
            # Dict: Chunk by key-value pairs. Resolve each pair's real span by
            # walking a cursor through the source and bounding each pair at the
            # start of the next key (or end of text) — an exact boundary rather
            # than a fixed-offset estimate.
            keys = list(data.keys())
            key_starts = []
            cursor = 0
            for k in keys:
                pos = text.find(f'"{k}"', cursor)
                key_starts.append(pos)
                if pos != -1:
                    cursor = pos + len(k) + 2
            for i, (k, v) in enumerate(data.items()):
                chunk_val = json.dumps({k: v}, indent=2)
                start_pos = key_starts[i]
                if start_pos == -1:
                    start_pos = 0
                    end_pos = len(text)
                else:
                    # End = start of the next locatable key, else end of text.
                    nxt = next((p for p in key_starts[i + 1:] if p != -1), len(text))
                    end_pos = nxt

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
            # List: Chunk by individual items. Walk a cursor forward so each
            # item is located after the previous one, and bound each item at the
            # next item's start (or end of text) — no fixed-offset estimate.
            # ponytail: content-prefix match is best-effort (primitives/repeats
            # can mislocate); a positional JSON scanner is the exact fix if a
            # real corpus needs precise per-item line spans (YAGNI for now).
            item_starts = []
            cursor = 0
            for item in data:
                probe = json.dumps(item)[:20]
                pos = text.find(probe, cursor) if probe else -1
                item_starts.append(pos)
                if pos != -1:
                    cursor = pos + max(len(probe), 1)
            for i, item in enumerate(data):
                chunk_val = json.dumps(item, indent=2)
                start_pos = item_starts[i]
                if start_pos == -1:
                    start_pos = 0
                    end_pos = len(text)
                else:
                    end_pos = next((p for p in item_starts[i + 1:] if p != -1), len(text))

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
