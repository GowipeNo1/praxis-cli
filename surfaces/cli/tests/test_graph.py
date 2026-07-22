"""Tests for all GraphContracts, Providers, Optimization, Validation, and Traversal — Sprint 38."""
import pytest

from surfaces.cli.runtime.index.contracts.index_contract import EntityKind, RelationshipKind, canonical_uri
from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
from surfaces.cli.runtime.graph.contracts.edge_contract import EdgeContract
from surfaces.cli.runtime.graph.contracts.graph_contract import GraphContract
from surfaces.cli.runtime.graph.contracts.graph_manifest import GraphManifest
from surfaces.cli.runtime.graph.validator import GraphValidator
from surfaces.cli.runtime.graph.optimizer import GraphOptimizer
from surfaces.cli.runtime.graph.builder import GraphBuilder
from surfaces.cli.runtime.graph.registry import build_default_registry
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.core.errors import (
    GraphValidationError, GraphIntegrityError, DuplicateNodeError, MissingEvidenceError
)


def make_ent(name: str, kind: str = "Class") -> EntityContract:
    return EntityContract(
        id=f"ent-{name}", name=name, kind=kind, repository="backend",
        document="a.py", chunk="c1", evidence_id="ev1", metadata={}
    )


class TestGraphContracts:
    def test_node_contract_roundtrip(self):
        n = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "Foo", {"k": 1}, ["ev1"])
        assert NodeContract.from_dict(n.to_dict()).uri == n.uri

    def test_edge_contract_roundtrip(self):
        e = EdgeContract("praxis://workspace/backend/entity/1", "praxis://workspace/backend/entity/2", RelationshipKind.CALLS, "ev1")
        assert EdgeContract.from_dict(e.to_dict()).source_uri == e.source_uri

    def test_graph_manifest_roundtrip(self):
        m = GraphManifest("1", "1", "1", "now", "sum", "1", 10, 20)
        assert GraphManifest.from_dict(m.to_dict()).checksum == m.checksum

    def test_graph_contract_traversal(self):
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, [])
        n2 = NodeContract("praxis://workspace/backend/entity/2", EntityKind.CLASS, "2", {}, [])
        n3 = NodeContract("praxis://workspace/backend/entity/3", EntityKind.CLASS, "3", {}, [])
        e1 = EdgeContract(n1.uri, n2.uri, RelationshipKind.CALLS, "ev1")
        e2 = EdgeContract(n3.uri, n1.uri, RelationshipKind.CALLS, "ev1")
        graph = GraphContract("backend", {n1.uri: n1, n2.uri: n2, n3.uri: n3}, [e1, e2], {})

        assert graph.exists(n1.uri)
        assert not graph.exists("ghost")
        assert graph.lookup(n1.uri) == n1
        assert graph.lookup("ghost") is None
        assert graph.children(n1.uri) == [n2.uri]
        assert graph.parents(n1.uri) == [n3.uri]
        assert graph.neighbors(n1.uri) == [n2.uri, n3.uri]
        
        # Paths
        assert graph.path(n1.uri, n1.uri) == [n1.uri]
        assert graph.path(n3.uri, n2.uri) == [n3.uri, n1.uri, n2.uri]
        assert graph.path(n2.uri, n3.uri) == []  # No path because of direction
        assert graph.path(n1.uri, "ghost") == []

        # Dict roundtrip
        serialized = graph.to_dict()
        deserialized = GraphContract.from_dict(serialized)
        assert deserialized.repository == graph.repository
        assert deserialized.nodes[n1.uri].uri == n1.uri


class TestGraphValidator:
    def test_validator_success(self):
        v = GraphValidator()
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, ["ev1"])
        n2 = NodeContract("praxis://workspace/backend/entity/2", EntityKind.CLASS, "2", {}, ["ev1"])
        e = EdgeContract(n1.uri, n2.uri, RelationshipKind.CALLS, "ev1")
        warnings, errors = v.validate([n1, n2], [e])
        assert not errors

    def test_validator_invalid_uri(self):
        v = GraphValidator()
        n = NodeContract("bad_uri", EntityKind.CLASS, "1", {}, ["ev1"])
        with pytest.raises(GraphValidationError):
            v.validate([n], [])

    def test_validator_duplicate_node(self):
        v = GraphValidator()
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, ["ev1"])
        n2 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "2", {}, ["ev1"])
        with pytest.raises(DuplicateNodeError):
            v.validate([n1, n2], [])

    def test_validator_dangling_edge(self):
        v = GraphValidator()
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, ["ev1"])
        e1 = EdgeContract("praxis://workspace/backend/entity/2", n1.uri, RelationshipKind.CALLS, "ev1")
        with pytest.raises(GraphIntegrityError):
            v.validate([n1], [e1])
            
        e2 = EdgeContract(n1.uri, "praxis://workspace/backend/entity/2", RelationshipKind.CALLS, "ev1")
        with pytest.raises(GraphIntegrityError):
            v.validate([n1], [e2])

    def test_validator_missing_evidence(self):
        v = GraphValidator()
        n = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, [])
        with pytest.raises(MissingEvidenceError):
            v.validate([n], [])

    def test_validator_edge_missing_evidence(self):
        v = GraphValidator()
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, ["ev1"])
        n2 = NodeContract("praxis://workspace/backend/entity/2", EntityKind.CLASS, "2", {}, ["ev1"])
        e = EdgeContract(n1.uri, n2.uri, RelationshipKind.CALLS, "")
        with pytest.raises(MissingEvidenceError):
            v.validate([n1, n2], [e])

    def test_validator_cycle_detection(self):
        v = GraphValidator()
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, ["ev1"])
        n2 = NodeContract("praxis://workspace/backend/entity/2", EntityKind.CLASS, "2", {}, ["ev1"])
        e1 = EdgeContract(n1.uri, n2.uri, RelationshipKind.CALLS, "ev1")
        e2 = EdgeContract(n2.uri, n1.uri, RelationshipKind.CALLS, "ev1")
        warnings, errors = v.validate([n1, n2], [e1, e2])
        assert any("Cycle detected" in w for w in warnings)

    def test_validator_duplicate_edges(self):
        v = GraphValidator()
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "1", {}, ["ev1"])
        n2 = NodeContract("praxis://workspace/backend/entity/2", EntityKind.CLASS, "2", {}, ["ev1"])
        e1 = EdgeContract(n1.uri, n2.uri, RelationshipKind.CALLS, "ev1")
        e2 = EdgeContract(n1.uri, n2.uri, RelationshipKind.CALLS, "ev1")
        warnings, errors = v.validate([n1, n2], [e1, e2])
        assert any("Duplicate edge removed" in w for w in warnings)


class TestGraphOptimizer:
    def test_optimization_merges_duplicates(self):
        opt = GraphOptimizer()
        n1 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "Foo", {"a": 1, "null_key": None}, ["ev1"])
        n2 = NodeContract("praxis://workspace/backend/entity/1", EntityKind.CLASS, "Foo", {"b": 2, "empty_key": ""}, ["ev2"])
        e1 = EdgeContract(n1.uri, n1.uri, RelationshipKind.CALLS, "ev1")
        e2 = EdgeContract(n1.uri, n1.uri, RelationshipKind.CALLS, "ev1") # duplicate edge
        
        nodes, edges = opt.optimize([n1, n2], [e1, e2])
        assert len(nodes) == 1
        assert len(edges) == 1
        assert "ev2" in nodes[n1.uri].evidence_ids
        assert nodes[n1.uri].metadata["b"] == 2
        assert "null_key" not in nodes[n1.uri].metadata
        assert "empty_key" not in nodes[n1.uri].metadata


class TestGraphBuilder:
    def test_build_statistics(self):
        reg = build_default_registry()
        builder = GraphBuilder(reg)
        ent1 = make_ent("Foo", kind="Class")
        ent2 = make_ent("bar", kind="Function")
        
        graph = builder.build("backend", "default", [ent1, ent2], [], [])
        assert graph.statistics["nodes"] >= 2
        assert graph.statistics["connected_components"] >= 1
        
        # Test max depth branch with empty node list
        empty_stats = builder._calculate_statistics({}, [])
        assert empty_stats["max_depth"] == 0


class TestProviders:
    def test_configuration_graph_provider(self):
        from surfaces.cli.runtime.graph.providers.configuration import ConfigurationGraphProvider
        from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
        p = ConfigurationGraphProvider()
        ent_config = EntityContract("c1", "db_url", "Config", "backend", "a.py", "chunk1", "ev1", {})
        ent_secret = EntityContract("s1", "db_password", "Secret", "backend", "a.py", "chunk1", "ev1", {})
        ent_env    = EntityContract("e1", "PORT", "Environment", "backend", "a.py", "chunk1", "ev1", {})
        
        claim = ClaimContract("cl1", "c1", "references", "s1", 1.0, "ev1", {})
        
        nodes, edges = p.build("backend", "ws", [ent_config, ent_secret, ent_env], [claim], [])
        assert len(nodes) == 3
        assert len(edges) == 1
        assert edges[0].relationship == RelationshipKind.REFERENCES

    def test_dependency_graph_provider(self):
        from surfaces.cli.runtime.graph.providers.dependency import DependencyGraphProvider
        from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
        p = DependencyGraphProvider()
        
        # 1. relative URIs
        rel1 = RelationshipContract("r1", "f1", "f2", "calls", "ev1", {})
        # 2. absolute URIs
        rel2 = RelationshipContract("r2", "praxis://workspace/backend/entity/f1", "praxis://workspace/backend/entity/f2", "imports", "ev1", {})
        # 3. invalid relationship type (fallback to USES)
        rel3 = RelationshipContract("r3", "f1", "f2", "ghost_rel", "ev1", {})

        nodes, edges = p.build("backend", "ws", [], [], [rel1, rel2, rel3])
        assert len(edges) == 3
        assert edges[0].relationship == RelationshipKind.CALLS
        assert edges[1].relationship == RelationshipKind.IMPORTS
        assert edges[2].relationship == RelationshipKind.USES


