"""MarkdownChunker — splits Markdown documents by headings."""
import re
from typing import FrozenSet, List

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.chunk.strategy import make_chunk_id, sha256_text, line_range_of

_HEADING_RE = re.compile(r"^(#{1,6}\s+.*)$", re.MULTILINE)


class MarkdownChunker:
    chunker_name: str = "markdown"
    supported_languages: FrozenSet[str] = frozenset({"markdown"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def chunk(self, doc: DocumentContract) -> List[ChunkContract]:
        text = doc.text
        if not text.strip():
            return []

        # Find all heading match positions
        matches = list(_HEADING_RE.finditer(text))
        if not matches:
            # Fallback to single chunk if no headings exist
            trimmed = text.strip()
            s_line, e_line = line_range_of(text, 0, len(text))
            return [ChunkContract(
                id=make_chunk_id(doc.id, 0),
                document_id=doc.id,
                workspace=doc.workspace,
                repository=doc.repository,
                path=doc.path,
                language=doc.language,
                index=0,
                start_line=s_line,
                end_line=e_line,
                checksum=sha256_text(trimmed),
                text=trimmed,
                metadata={"strategy": "full_fallback", "heading": None},
            )]

        chunks = []
        idx = 0
        
        # 1. Preamble chunk (before first heading)
        preamble_end = matches[0].start()
        preamble = text[:preamble_end].strip()
        if preamble:
            s_line, e_line = line_range_of(text, 0, preamble_end)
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
                checksum=sha256_text(preamble),
                text=preamble,
                metadata={"strategy": "markdown_section", "heading": "Preamble"},
            ))
            idx += 1

        # 2. Heading-based sections
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            
            section_text = text[start:end].strip()
            if not section_text:
                continue
                
            heading_title = match.group(1).strip()
            s_line, e_line = line_range_of(text, start, end)
            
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
                checksum=sha256_text(section_text),
                text=section_text,
                metadata={"strategy": "markdown_section", "heading": heading_title},
            ))
            idx += 1

        return chunks
