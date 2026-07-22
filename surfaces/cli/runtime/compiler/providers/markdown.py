"""MarkdownCompiler — compiles markdown sections and headers into Policy/Section entities."""
import re
from typing import FrozenSet, List, Tuple

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.compiler.extractors.evidence import (
    build_evidence, make_evidence_id, make_entity_id, make_claim_id, make_relationship_id,
)


class MarkdownCompiler:
    compiler_name: str = "markdown"
    supported_languages: FrozenSet[str] = frozenset({"markdown"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def compile_chunk(
        self,
        chunk: ChunkContract,
        workspace: str,
    ) -> Tuple[List[EntityContract], List[ClaimContract], List[RelationshipContract]]:
        ev = build_evidence(chunk)
        ev_id = make_evidence_id(ev)

        entities = []
        claims = []
        relationships = []

        # Determine heading name
        heading = chunk.metadata.get("heading")
        if not heading:
            heading = "Document Preamble"

        # Determine entity kind based on title (e.g. contains "rule" or "policy" -> Policy, else Section)
        is_policy = any(w in heading.lower() for w in ("rule", "policy", "adr", "standard"))
        kind = "Policy" if is_policy else "Section"

        section_ent_id = make_entity_id(workspace, chunk.repository, chunk.path, heading)
        section_ent = EntityContract(
            id=section_ent_id,
            name=heading,
            kind=kind,
            repository=chunk.repository,
            document=chunk.path,
            chunk=chunk.id,
            evidence_id=ev_id,
            metadata={"heading_level": heading.count("#") if heading.startswith("#") else 0},
        )
        entities.append(section_ent)

        # Claim: Repository contains Section/Policy
        c_id = make_claim_id(chunk.repository, "defines", heading)
        claims.append(ClaimContract(
            id=c_id,
            subject=chunk.repository,
            predicate="defines",
            object=heading,
            confidence=0.9,
            evidence=ev_id,
            metadata={},
        ))

        return entities, claims, relationships
