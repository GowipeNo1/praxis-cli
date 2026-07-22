"""
SourceChunker — splits source code (Python, JS, Go, Rust, etc.) by classes,
functions, or fallback block sizes.
"""
import re
from typing import FrozenSet, List

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.chunk.strategy import make_chunk_id, sha256_text, line_range_of

# Matches common function/class declarations at start of line
_DECL_RE = re.compile(
    r"^(\s*(?:class|def|async\s+def|fn|func|function|void|int|public|private|struct)\s+\w+)",
    re.MULTILINE
)


class SourceChunker:
    chunker_name: str = "source"
    supported_languages: FrozenSet[str] = frozenset({
        "python", "typescript", "tsx", "javascript", "jsx",
        "go", "rust", "java", "kotlin", "cpp", "c", "csharp", "sql",
    })

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def chunk(self, doc: DocumentContract) -> List[ChunkContract]:
        text = doc.text
        if not text.strip():
            return []

        # Find declarations
        matches = list(_DECL_RE.finditer(text))
        if not matches:
            # Fallback to lines chunking if no declaration markers found
            return self._fallback_lines_chunk(doc)

        chunks = []
        idx = 0

        # Preamble (e.g. imports, header comments)
        first_decl_start = matches[0].start()
        preamble = text[:first_decl_start].strip()
        if preamble:
            s_line, e_line = line_range_of(text, 0, first_decl_start)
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
                metadata={"strategy": "code_preamble", "declaration": None},
            ))
            idx += 1

        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            
            block_text = text[start:end].strip()
            if not block_text:
                continue
                
            decl_name = match.group(1).strip()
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
                checksum=sha256_text(block_text),
                text=block_text,
                metadata={"strategy": "code_block", "declaration": decl_name},
            ))
            idx += 1

        return chunks

    def _fallback_lines_chunk(self, doc: DocumentContract) -> List[ChunkContract]:
        """Default fallback: split file into chunks of ~50 lines each."""
        lines = doc.text.splitlines()
        chunks = []
        idx = 0
        chunk_size = 50
        
        for i in range(0, len(lines), chunk_size):
            chunk_lines = lines[i:i + chunk_size]
            chunk_text = "\n".join(chunk_lines)
            if not chunk_text.strip():
                continue
            s_line = i + 1
            e_line = i + len(chunk_lines)
            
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
                checksum=sha256_text(chunk_text),
                text=chunk_text,
                metadata={"strategy": "line_fallback"},
            ))
            idx += 1
            
        return chunks
