"""YamlCompiler — compiles YAML keys into Config/Data entities."""
from typing import FrozenSet, List, Tuple

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.compiler.extractors.evidence import (
    build_evidence, make_evidence_id, make_entity_id, make_claim_id, make_relationship_id,
)


class YamlCompiler:
    compiler_name: str = "yaml"
    supported_languages: FrozenSet[str] = frozenset({"yaml"})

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

        key = chunk.metadata.get("key", "YAML_Root")
        name = f"Key_{key}"
        ent_id = make_entity_id(workspace, chunk.repository, chunk.path, name)
        
        entities.append(EntityContract(
            id=ent_id,
            name=name,
            kind="Config",
            repository=chunk.repository,
            document=chunk.path,
            chunk=chunk.id,
            evidence_id=ev_id,
            metadata={"yaml_key": key},
        ))

        claims.append(ClaimContract(
            id=make_claim_id(chunk.path, "defines", name),
            subject=chunk.path,
            predicate="defines",
            object=name,
            confidence=1.0,
            evidence=ev_id,
            # `Key_<key>` is a synthesized identifier, not a verbatim quote of
            # the chunk — structural, so the ADR-0001 gate exempts it.
            metadata={"structural": True},
        ))

        return entities, claims, relationships
