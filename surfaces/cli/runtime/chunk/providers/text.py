"""TextChunker — splits plain text files into paragraph chunks."""
from typing import FrozenSet, List

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.chunk.strategy import make_chunk_id, sha256_text, line_range_of


class TextChunker:
    chunker_name: str = "text"
    supported_languages: FrozenSet[str] = frozenset({"unknown"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def chunk(self, doc: DocumentContract) -> List[ChunkContract]:
        text = doc.text
        if not text.strip():
            return []

        chunks = []
        # Split by double newline or blank lines
        parts = text.split("\n\n")
        
        char_idx = 0
        idx = 0
        
        for part in parts:
            if not part.strip():
                # Advance char_idx over whitespace/newline
                char_idx += len(part) + 2
                continue
                
            start_pos = text.find(part, char_idx)
            if start_pos == -1:
                start_pos = char_idx
                
            end_pos = start_pos + len(part)
            char_idx = end_pos + 2  # account for \n\n delimiter
            
            s_line, e_line = line_range_of(text, start_pos, end_pos)
            trimmed = part.strip()
            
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
                checksum=sha256_text(trimmed),
                text=trimmed,
                metadata={"strategy": "paragraphs"},
            ))
            idx += 1
            
        return chunks
