"""Tests for Policy Engine contracts, parser, evaluator and providers."""
import pytest
from pathlib import Path

from surfaces.cli.runtime.policy.contracts.policy_contract import PolicyContract, PolicySeverity
from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract, RuleCategory
from surfaces.cli.runtime.policy.contracts.violation_contract import ViolationContract
from surfaces.cli.runtime.policy.contracts.evaluation_contract import EvaluationContract
from surfaces.cli.runtime.policy.parser import PolicyParser
from surfaces.cli.runtime.policy.evaluator import PolicyEvaluator
from surfaces.cli.runtime.policy.registry import build_default_registry
from surfaces.cli.core.errors import PolicyValidationError, RuleEvaluationError


class TestPolicyContracts:
    def test_contracts_roundtrip(self):
        r = RuleContract("rule1", "forbidden_imports: surfaces -> core", RuleCategory.ARCHITECTURE)
        p = PolicyContract("policy1", "Name", "Desc", [r], PolicySeverity.HIGH)
        assert p.id == "policy1"
        assert p.rules[0].id == "rule1"

    def test_violation_dict(self):
        v = ViolationContract("p1", "r1", "uri1", [], PolicySeverity.CRITICAL, "msg")
        assert v.to_dict()["severity"] == "CRITICAL"


class TestPolicyParser:
    def test_parse_valid_dict(self):
        parser = PolicyParser()
        data = {
            "id": "policy1",
            "name": "Sec",
            "description": "Desc",
            "severity": "CRITICAL",
            "rules": [
                {"id": "r1", "expression": "search_for: secret", "category": "security"}
            ]
        }
        policy = parser.parse_dict(data)
        assert policy.id == "policy1"
        assert policy.severity == PolicySeverity.CRITICAL
        assert len(policy.rules) == 1

    def test_parse_invalid_raises(self):
        parser = PolicyParser()
        with pytest.raises(PolicyValidationError):
            parser.parse_dict({})

    def test_parser_file_not_found(self):
        parser = PolicyParser()
        with pytest.raises(PolicyValidationError):
            parser.parse_file(Path("nonexistent.json"))

    def test_parser_unsupported_extension(self, tmp_path):
        parser = PolicyParser()
        f = tmp_path / "policy.txt"; f.write_text("content")
        with pytest.raises(PolicyValidationError):
            parser.parse_file(f)

    def test_parser_corrupt_content(self, tmp_path):
        parser = PolicyParser()
        f = tmp_path / "policy.json"; f.write_text("corrupt{")
        with pytest.raises(PolicyValidationError):
            parser.parse_file(f)

    def test_parser_invalid_rule_schema(self):
        parser = PolicyParser()
        data = {
            "id": "p1", "name": "N", "description": "D", "severity": "INFO",
            "rules": [
                {"id": "r1", "category": "security"} # missing expression
            ]
        }
        with pytest.raises(PolicyValidationError):
            parser.parse_dict(data)

    def test_parser_invalid_severity(self):
        parser = PolicyParser()
        data = {
            "id": "p1", "name": "N", "description": "D", "severity": "GHOST",
            "rules": [
                {"id": "r1", "expression": "e", "category": "security"}
            ]
        }
        with pytest.raises(PolicyValidationError):
            parser.parse_dict(data)

    def test_parser_invalid_rule_category(self):
        parser = PolicyParser()
        data = {
            "id": "p1", "name": "N", "description": "D", "severity": "INFO",
            "rules": [
                {"id": "r1", "expression": "e", "category": "ghost_category"}
            ]
        }
        with pytest.raises(PolicyValidationError):
            parser.parse_dict(data)

    def test_registry_missing(self):
        from surfaces.cli.runtime.policy.registry import PolicyRegistry
        reg = PolicyRegistry()
        with pytest.raises(KeyError):
            reg.get(RuleCategory.SECURITY)



class TestEvaluator:
    def test_evaluator_dispatch(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime

        reg = build_default_registry()
        evaluator = PolicyEvaluator(reg)

        runtime = MagicMock(spec=KnowledgeRuntime)
        r = RuleContract("rule1", "forbidden_imports: surfaces -> core", RuleCategory.ARCHITECTURE)
        p = PolicyContract("policy1", "Name", "Desc", [r], PolicySeverity.HIGH)

        # Mock graph containing a forbidden import edge
        graph = MagicMock()
        edge = MagicMock()
        edge.relationship.value = "imports"
        edge.source = "surfaces/cli/main.py"
        edge.target = "core/company_brain/engine.py"
        
        edge2 = MagicMock()
        edge2.relationship.value = "contains"
        edge2.source = "surfaces"
        edge2.target = "main"

        graph.edges = {"edge1": edge, "edge2": edge2}
        runtime.graph.return_value = graph

        violations = evaluator.evaluate("backend", p, runtime)
        assert len(violations) == 1
        assert violations[0].policy_id == "policy1"
        assert violations[0].severity == PolicySeverity.HIGH

    def test_evaluator_does_not_mutate_provider_violations(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime

        original = ViolationContract(
            policy_id="", rule_id="rule1", uri="u",
            evidence_ids=[], severity=PolicySeverity.LOW, message="m",
        )
        mock_prov = MagicMock()
        mock_prov.evaluate_rule.return_value = [original]

        reg = build_default_registry()
        reg.register(RuleCategory.ARCHITECTURE, mock_prov)
        evaluator = PolicyEvaluator(reg)

        r = RuleContract("rule1", "forbidden_imports: a -> b", RuleCategory.ARCHITECTURE)
        p = PolicyContract("policy1", "N", "D", [r], PolicySeverity.HIGH)
        out = evaluator.evaluate("backend", p, MagicMock(spec=KnowledgeRuntime))

        # returned copy carries the policy's id/severity; the original is untouched
        assert out[0].policy_id == "policy1" and out[0].severity == PolicySeverity.HIGH
        assert original.policy_id == "" and original.severity == PolicySeverity.LOW

    def test_evaluator_error_raises(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime

        reg = build_default_registry()
        evaluator = PolicyEvaluator(reg)
        runtime = MagicMock(spec=KnowledgeRuntime)
        
        # force provider search/eval to raise
        runtime.graph.side_effect = ValueError("graph load fails")
        r = RuleContract("rule1", "forbidden_imports: a -> b", RuleCategory.ARCHITECTURE)
        p = PolicyContract("policy1", "N", "D", [r], PolicySeverity.MEDIUM)

        # However, evaluator catches this if provider evaluation fails or raises. Wait, does provider raise?
        # Yes, ArchitecturePolicyProvider handles Exception but let's make registry get raise or mock provider evaluate_rule to raise
        mock_prov = MagicMock()
        mock_prov.evaluate_rule.side_effect = ValueError("evaluation fails")
        evaluator._registry.register(RuleCategory.ARCHITECTURE, mock_prov)

        with pytest.raises(RuleEvaluationError):
            evaluator.evaluate("backend", p, runtime)


class TestPolicyProviders:
    def test_dependency_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime
        from surfaces.cli.runtime.policy.providers.dependency import DependencyPolicyProvider
        from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract, RuleCategory
        
        runtime = MagicMock(spec=KnowledgeRuntime)
        graph = MagicMock()
        edge = MagicMock()
        edge.relationship.value = "imports"
        edge.source = "main.py"
        edge.target = "urllib3.poolmanager"
        graph.edges = {"e1": edge}
        runtime.graph.return_value = graph

        p = DependencyPolicyProvider()
        rule = RuleContract("r1", "forbidden_dependency: urllib3", RuleCategory.DEPENDENCY)
        violations = p.evaluate_rule("backend", rule, runtime)
        assert len(violations) == 1
        assert "urllib3" in violations[0].message

        # error path
        runtime.graph.side_effect = ValueError()
        assert p.evaluate_rule("backend", rule, runtime) == []

    def test_documentation_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime
        from surfaces.cli.runtime.policy.providers.documentation import DocumentationPolicyProvider
        from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract, RuleCategory
        from surfaces.cli.runtime.graph.contracts.node_contract import NodeContract
        from surfaces.cli.runtime.index.contracts.index_contract import EntityKind
        
        runtime = MagicMock(spec=KnowledgeRuntime)
        graph = MagicMock()
        node = NodeContract("praxis://workspace/backend/entity/foo", EntityKind.CLASS, "foo", {}, [])
        graph.nodes = {"n1": node}
        runtime.graph.return_value = graph

        p = DocumentationPolicyProvider()
        rule = RuleContract("r1", "require_docstring: .*", RuleCategory.DOCUMENTATION)
        violations = p.evaluate_rule("backend", rule, runtime)
        assert len(violations) == 1
        assert "Missing documentation" in violations[0].message

        # error path
        runtime.graph.side_effect = ValueError()
        assert p.evaluate_rule("backend", rule, runtime) == []

    def test_security_provider(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime
        from surfaces.cli.runtime.policy.providers.security import SecurityPolicyProvider
        from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract, RuleCategory
        from surfaces.cli.runtime.retrieval.contracts.context_contract import ContextContract
        from surfaces.cli.runtime.retrieval.contracts.retrieval_result import RetrievalResult
        
        runtime = MagicMock(spec=KnowledgeRuntime)
        res = RetrievalResult("config.json", 1.0, "password=123", "security", {})
        context = ContextContract("password", [res], {}, {})
        runtime.retrieve.return_value = context

        p = SecurityPolicyProvider()
        rule = RuleContract("r1", "search_for: password", RuleCategory.SECURITY)
        violations = p.evaluate_rule("backend", rule, runtime)
        assert len(violations) == 1
        assert "Possible secret pattern" in violations[0].message

    def test_configuration_provider_error(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime
        from surfaces.cli.runtime.policy.providers.configuration import ConfigurationPolicyProvider
        from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract, RuleCategory

        runtime = MagicMock(spec=KnowledgeRuntime)
        runtime.indexes.side_effect = ValueError()
        p = ConfigurationPolicyProvider()
        rule = RuleContract("r1", "require_config: debug", RuleCategory.CONFIGURATION)
        assert p.evaluate_rule("backend", rule, runtime) == []

    def test_architecture_provider_error(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime
        from surfaces.cli.runtime.policy.providers.architecture import ArchitecturePolicyProvider
        from surfaces.cli.runtime.policy.contracts.rule_contract import RuleContract, RuleCategory

        runtime = MagicMock(spec=KnowledgeRuntime)
        runtime.graph.side_effect = ValueError()
        p = ArchitecturePolicyProvider()
        rule = RuleContract("r1", "forbidden_imports: surfaces -> core", RuleCategory.ARCHITECTURE)
        assert p.evaluate_rule("backend", rule, runtime) == []



