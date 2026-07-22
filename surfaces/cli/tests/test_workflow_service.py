"""Tests for WorkflowService, WorkflowStore and WorkflowRuntime integration."""
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime
from surfaces.cli.runtime.services.workflow_service import WorkflowService
from surfaces.cli.runtime.workflow.runtime import WorkflowRuntime
from surfaces.cli.core.errors import WorkflowRuntimeError, TaskExecutionError


def setup_service(tmp_path):
    # Mock serve boundaries
    runtime = MagicMock(spec=KnowledgeRuntime)
    policy_runtime = MagicMock(spec=PolicyRuntime)

    svc = WorkflowService(runtime, policy_runtime, tmp_path)
    workflow_runtime = WorkflowRuntime(svc)
    return workflow_runtime, svc


class TestWorkflowService:
    def test_workflow_execution(self, tmp_path):
        runtime, svc = setup_service(tmp_path)

        # Save nightly analysis workflow
        wf_data = {
            "id": "nightly", "name": "Nightly Check", "description": "Desc",
            "tasks": [
                {"id": "t1", "provider": "graph", "action": "refresh"},
                {"id": "t2", "provider": "policy", "action": "evaluate", "depends_on": ["t1"]}
            ]
        }
        svc._store.save_workflow("nightly", wf_data)

        # Run
        res = runtime.execute("backend", "nightly")
        assert res.status.value == "SUCCESS"
        assert len(res.task_results) == 2

        # Verify diagnostics
        assert runtime.diagnostics()["tasks"] == 2

        # Verify statistics
        stats = runtime.statistics("backend")
        assert stats["total_workflows"] == 1

        # Verify explain history
        hist = runtime.explain("nightly")
        assert len(hist) == 1

    def test_workflow_not_found(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        with pytest.raises(WorkflowRuntimeError):
            runtime.execute("backend", "ghost")

    def test_task_execution_failure(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        wf_data = {
            "id": "wf", "name": "N", "description": "D",
            "tasks": [
                {"id": "t1", "provider": "policy", "action": "evaluate"}
            ]
        }
        svc._store.save_workflow("wf", wf_data)

        # Force policy evaluation exception
        svc._policy_runtime.evaluate.side_effect = ValueError("eval error")
        res = runtime.execute("backend", "wf")
        # Should gracefully log FAILED status
        assert res.status.value == "FAILED"
        assert "eval error" in res.task_results[0]["error"]

    def test_store_corrupted_workflow_file(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        wf_dir = tmp_path / "workflows"
        wf_dir.mkdir(parents=True, exist_ok=True)
        (wf_dir / "bad.json").write_text("corrupted", encoding="utf-8")
        assert len(svc._store.list_workflows()) == 0

    def test_store_corrupted_execution_file(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        exec_dir = tmp_path / "executions"
        exec_dir.mkdir(parents=True, exist_ok=True)
        (exec_dir / "wf_bad.json").write_text("corrupted", encoding="utf-8")
        assert len(svc._store.load_executions("wf")) == 0

    def test_provider_executions(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        # Mock index file stats and graph
        svc._runtime.indexes.return_value = MagicMock(statistics={"files": ["f1", "f2"]})
        svc._runtime.graph.return_value = MagicMock(nodes=["n1"])

        wf_data = {
            "id": "wf", "name": "N", "description": "D",
            "tasks": [
                {"id": "t1", "provider": "compiler", "action": "scan"},
                {"id": "t2", "provider": "graph", "action": "refresh"},
                {"id": "t3", "provider": "retrieval", "action": "query", "parameters": {"query": "test", "max_results": 2}},
                {"id": "t4", "provider": "report", "action": "generate"}
            ]
        }
        svc._store.save_workflow("wf", wf_data)
        res = runtime.execute("backend", "wf")
        assert res.status.value == "SUCCESS"
        assert res.task_results[0]["output"]["files_scanned"] == 2
        assert res.task_results[1]["output"]["nodes_count"] == 1
        assert res.task_results[2]["output"]["matches"] == len(svc._runtime.retrieve.return_value.results)
        assert res.task_results[3]["output"]["status"] == "COMPLETED"

    def test_provider_executions_errors(self, tmp_path):
        runtime, svc = setup_service(tmp_path)
        # Force compiler/graph raise
        svc._runtime.indexes.side_effect = ValueError()
        svc._runtime.graph.side_effect = ValueError()

        wf_data = {
            "id": "wf", "name": "N", "description": "D",
            "tasks": [
                {"id": "t1", "provider": "compiler", "action": "scan"},
                {"id": "t2", "provider": "graph", "action": "refresh"}
            ]
        }
        svc._store.save_workflow("wf", wf_data)
        res = runtime.execute("backend", "wf")
        assert res.status.value == "SUCCESS"
        assert res.task_results[0]["output"]["files_scanned"] == 0
        assert res.task_results[1]["output"]["nodes_count"] == 0

