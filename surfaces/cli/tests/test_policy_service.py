"""Tests for PolicyService, PolicyStore and PolicyRuntime integration."""
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.services.policy_service import PolicyService
from surfaces.cli.runtime.policy.runtime import PolicyRuntime
from surfaces.cli.runtime.policy.contracts.policy_contract import PolicySeverity


def setup_service(tmp_path):
    # Mock runtime
    runtime = MagicMock(spec=KnowledgeRuntime)
    manifest = MagicMock()
    manifest.checksum = "abcdef12"
    manifest.statistics = {"metadata": {"debug": True}}
    runtime.indexes.return_value = manifest

    svc = PolicyService(runtime, tmp_path)
    policy_runtime = PolicyRuntime(svc)
    return policy_runtime, svc


class TestPolicyService:
    def test_incremental_evaluation(self, tmp_path):
        runtime, svc = setup_service(tmp_path)

        # Save a sample policy
        policy_data = {
            "id": "policy1",
            "name": "Config Policy",
            "description": "Ensure debug is not configured",
            "severity": "CRITICAL",
            "rules": [
                {"id": "r1", "expression": "require_config: debug", "category": "configuration"}
            ]
        }
        svc._store.save_policy("policy1", policy_data)

        # First evaluation
        results = runtime.evaluate("backend")
        assert len(results) == 1
        assert results[0].passed is True  # debug key is present in statistics

        # Diagnostics verify
        diag = runtime.diagnostics()
        assert diag["policies"] == 1

        # Second evaluation should load from cache
        with patch.object(svc._evaluator, "evaluate") as mock_eval:
            cached_results = runtime.evaluate("backend")
            assert len(cached_results) == 1
            mock_eval.assert_not_called()

    def test_evaluation_violation(self, tmp_path):
        runtime, svc = setup_service(tmp_path)

        # Save a sample policy with failing key config
        policy_data = {
            "id": "policy1",
            "name": "Config Policy",
            "description": "Ensure secret key is configured",
            "severity": "HIGH",
            "rules": [
                {"id": "r1", "expression": "require_config: secret_key", "category": "configuration"}
            ]
        }
        svc._store.save_policy("policy1", policy_data)

        results = runtime.evaluate("backend", force=True)
        assert len(results) == 1
        assert results[0].passed is False
        assert len(results[0].violations) == 1
        assert results[0].violations[0].severity == PolicySeverity.HIGH

    def test_statistics(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        stats = runtime.statistics("backend")
        assert stats["total_policies"] == 0

    def test_disabled_policy(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        policy_data = {
            "id": "policy1", "name": "N", "description": "D", "severity": "LOW",
            "enabled": False,
            "rules": [{"id": "r1", "expression": "require_config: debug", "category": "configuration"}]
        }
        svc._store.save_policy("policy1", policy_data)
        results = runtime.evaluate("backend", force=True)
        assert len(results) == 0

    def test_missing_manifest_checksum(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        # Mock runtime index method to raise
        svc._runtime.indexes.side_effect = ValueError("no manifest")
        
        policy_data = {
            "id": "policy1", "name": "N", "description": "D", "severity": "LOW",
            "rules": [{"id": "r1", "expression": "require_config: debug", "category": "configuration"}]
        }
        svc._store.save_policy("policy1", policy_data)
        results = runtime.evaluate("backend", force=True)
        # Should gracefully evaluate and complete even if manifest checksum load fails
        assert len(results) == 1

    def test_find_policy_by_id_none(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        assert svc._find_policy_by_id("ghost") is None

    def test_corrupted_cached_report(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        # Write corrupted report to reports directory
        rep_dir = tmp_path / "results" / "reports"
        rep_dir.mkdir(parents=True, exist_ok=True)
        # 1. Invalid JSON format
        (rep_dir / "backend_report.json").write_text("corrupted", encoding="utf-8")
        assert svc._store.load_cached_report("backend", "checksum") is None

        # 2. Checksum mismatch
        (rep_dir / "backend_report.json").write_text('{"checksum": "different", "results": []}', encoding="utf-8")
        assert svc._store.load_cached_report("backend", "checksum") is None

    def test_corrupted_policy_file(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        # Write corrupted yaml/json file under policies directory
        p_dir = tmp_path / "policies"
        p_dir.mkdir(parents=True, exist_ok=True)
        (p_dir / "bad_policy.yaml").write_text("tabs: \t forbidden", encoding="utf-8")
        # listing policies should skip corrupted policy and return empty list
        assert len(svc._store.list_policies()) == 0


