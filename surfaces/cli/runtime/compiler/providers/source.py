"""SourceCompiler — compiles source code chunks (Python, JS, etc.) into Class/Function entities."""
import re
from typing import FrozenSet, List, Tuple

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.compiler.extractors.evidence import (
    build_evidence, make_evidence_id, make_entity_id, make_claim_id, make_relationship_id,
)

# Extract name from class or def declaration line
_NAME_RE = re.compile(r"(?:class|def|fn|func|function|struct)\s+(\w+)")


class SourceCompiler:
    compiler_name: str = "source"
    supported_languages: FrozenSet[str] = frozenset({
        "python", "typescript", "tsx", "javascript", "jsx",
        "go", "rust", "java", "kotlin", "cpp", "c", "csharp", "sql",
    })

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

        decl = chunk.metadata.get("declaration")
        if decl:
            match = _NAME_RE.search(decl)
            name = match.group(1) if match else decl.strip()
            
            is_class = "class" in decl or "struct" in decl
            kind = "Class" if is_class else "Function"
            
            ent_id = make_entity_id(workspace, chunk.repository, chunk.path, name)
            entities.append(EntityContract(
                id=ent_id,
                name=name,
                kind=kind,
                repository=chunk.repository,
                document=chunk.path,
                chunk=chunk.id,
                evidence_id=ev_id,
                metadata={"declaration": decl},
            ))

            # Claim: Document contains class/function
            claims.append(ClaimContract(
                id=make_claim_id(chunk.path, "contains", name),
                subject=chunk.path,
                predicate="contains",
                object=name,
                confidence=1.0,
                evidence=ev_id,
                metadata={},
            ))

            # Relation: Repository defines class/function
            relationships.append(RelationshipContract(
                id=make_relationship_id(chunk.repository, ent_id, "defines"),
                source=chunk.repository,
                target=ent_id,
                type="contains",
                evidence_id=ev_id,
                metadata={},
            ))
        else:
            # Fallback line chunk: treat as a general code block
            block_name = f"CodeBlock_{chunk.index}"
            ent_id = make_entity_id(workspace, chunk.repository, chunk.path, block_name)
            entities.append(EntityContract(
                id=ent_id,
                name=block_name,
                kind="Function",
                repository=chunk.repository,
                document=chunk.path,
                chunk=chunk.id,
                evidence_id=ev_id,
                metadata={},
            ))

        return entities, claims, relationships
