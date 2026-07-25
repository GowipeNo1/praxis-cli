"""TextCompiler — extracts paragraphs and files as basic config/plain text entities."""
from typing import FrozenSet, List, Tuple

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.compiler.extractors.evidence import (
    build_evidence, make_evidence_id, make_entity_id, make_claim_id, make_relationship_id,
)


class TextCompiler:
    compiler_name: str = "text"
    supported_languages: FrozenSet[str] = frozenset({"unknown"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def compile_chunk(
        self,
        chunk: ChunkContract,
        workspace: str,
    ) -> Tuple[List[EntityContract], List[ClaimContract], List[RelationshipContract]]:
        ev = build_evidence(chunk)
        ev_id = make_evidence_id(ev)

        # Entity 1: The document itself
        doc_ent_id = make_entity_id(workspace, chunk.repository, chunk.path, "Document")
        doc_ent = EntityContract(
            id=doc_ent_id,
            name=chunk.path,
            kind="Config",
            repository=chunk.repository,
            document=chunk.path,
            chunk=chunk.id,
            evidence_id=ev_id,
            metadata={"lines": chunk.end_line - chunk.start_line + 1},
        )

        # Claim 1: Repository contains Document
        repo_claim_id = make_claim_id(chunk.repository, "contains", chunk.path)
        repo_claim = ClaimContract(
            id=repo_claim_id,
            subject=chunk.repository,
            predicate="contains",
            object=chunk.path,
            confidence=1.0,
            evidence=ev_id,
            # object is the file path, a structural fact about the source, not a
            # verbatim quote of the chunk — the ADR-0001 gate exempts it.
            metadata={"structural": True},
        )

        return [doc_ent], [repo_claim], []
