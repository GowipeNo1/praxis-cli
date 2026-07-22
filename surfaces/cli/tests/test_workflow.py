"""Tests for Workflow DAG parsing, topological sort, and providers."""
import pytest
from pathlib import Path

from surfaces.cli.runtime.workflow.contracts.workflow_contract import WorkflowContract
from surfaces.cli.runtime.workflow.contracts.task_contract import TaskContract, TaskType
from surfaces.cli.runtime.workflow.contracts.execution_contract import ExecutionContract, ExecutionStatus
from surfaces.cli.runtime.workflow.parser import WorkflowParser
from surfaces.cli.runtime.workflow.executor import WorkflowExecutor
from surfaces.cli.runtime.workflow.registry import build_default_registry
from surfaces.cli.core.errors import WorkflowValidationError, DependencyResolutionError, TaskExecutionError


class TestWorkflowContracts:
    def test_contracts(self):
        t = TaskContract("t1", "policy", "evaluate")
        w = WorkflowContract("w1", "name", "desc", [t])
        assert w.id == "w1"
        assert w.tasks[0].id == "t1"

    def test_execution_dict(self):
        e = ExecutionContract("w1", ExecutionStatus.SUCCESS, "start", "end", [], {})
        assert e.to_dict()["status"] == "SUCCESS"


class TestWorkflowParser:
    def test_parse_valid(self):
        parser = WorkflowParser()
        data = {
            "id": "wf1", "name": "WF", "description": "D",
            "tasks": [
                {"id": "t1", "provider": "policy", "action": "evaluate"}
            ]
        }
        wf = parser.parse_dict(data)
        assert wf.id == "wf1"
        assert len(wf.tasks) == 1

    def test_parser_valid_yaml(self, tmp_path):
        parser = WorkflowParser()
        f = tmp_path / "wf.yaml"
        f.write_text("id: wf2\nname: WF\ndescription: D\ntasks:\n  - id: t1\n    provider: policy\n    action: evaluate", encoding="utf-8")
        wf = parser.parse_file(f)
        assert wf.id == "wf2"
        assert len(wf.tasks) == 1


    def test_parse_invalid_raises(self):
        parser = WorkflowParser()
        with pytest.raises(WorkflowValidationError):
            parser.parse_dict({})

    def test_parser_file_not_found(self):
        parser = WorkflowParser()
        with pytest.raises(WorkflowValidationError):
            parser.parse_file(Path("nonexistent.json"))

    def test_parser_unsupported_extension(self, tmp_path):
        parser = WorkflowParser()
        f = tmp_path / "wf.txt"; f.write_text("content")
        with pytest.raises(WorkflowValidationError):
            parser.parse_file(f)

    def test_parser_corrupt_content(self, tmp_path):
        parser = WorkflowParser()
        f = tmp_path / "wf.json"; f.write_text("corrupt{")
        with pytest.raises(WorkflowValidationError):
            parser.parse_file(f)

    def test_parser_missing_keys(self):
        parser = WorkflowParser()
        with pytest.raises(WorkflowValidationError):
            parser.parse_dict({"id": "wf"})

    def test_parser_invalid_task_schema(self):
        parser = WorkflowParser()
        data = {
            "id": "wf", "name": "N", "description": "D",
            "tasks": [
                {"id": "t1", "provider": "policy"} # missing action
            ]
        }
        with pytest.raises(WorkflowValidationError):
            parser.parse_dict(data)



class TestExecutor:
    def test_topological_sort(self):
        reg = build_default_registry()
        executor = WorkflowExecutor(reg)

        t1 = TaskContract("t1", "policy", "evaluate", depends_on=["t2"])
        t2 = TaskContract("t2", "graph", "refresh")
        
        ordered = executor._topological_sort([t1, t2])
        assert ordered[0].id == "t2"
        assert ordered[1].id == "t1"

    def test_cyclic_dependency_raises(self):
        reg = build_default_registry()
        executor = WorkflowExecutor(reg)

        t1 = TaskContract("t1", "policy", "evaluate", depends_on=["t2"])
        t2 = TaskContract("t2", "graph", "refresh", depends_on=["t1"])

        with pytest.raises(DependencyResolutionError):
            executor._topological_sort([t1, t2])

    def test_missing_dependency_raises(self):
        reg = build_default_registry()
        executor = WorkflowExecutor(reg)
        t1 = TaskContract("t1", "policy", "evaluate", depends_on=["ghost"])

        with pytest.raises(DependencyResolutionError):
            executor._topological_sort([t1])

    def test_registry_missing(self):
        from surfaces.cli.runtime.workflow.registry import WorkflowRegistry
        reg = WorkflowRegistry()
        with pytest.raises(KeyError):
            reg.get("ghost")

    def test_providers_invalid_actions(self):
        from unittest.mock import MagicMock
        from surfaces.cli.runtime.runtime import KnowledgeRuntime
        from surfaces.cli.runtime.policy.runtime import PolicyRuntime
        from surfaces.cli.runtime.workflow.providers.retrieval import RetrievalWorkflowProvider
        from surfaces.cli.runtime.workflow.providers.policy import PolicyWorkflowProvider
        from surfaces.cli.runtime.workflow.providers.graph import GraphWorkflowProvider
        from surfaces.cli.runtime.workflow.providers.compiler import CompilerWorkflowProvider
        from surfaces.cli.runtime.workflow.providers.report import ReportWorkflowProvider

        r_rt = MagicMock(spec=KnowledgeRuntime)
        p_rt = MagicMock(spec=PolicyRuntime)

        assert RetrievalWorkflowProvider().execute_task("repo", "bad", {}, r_rt, p_rt) == {}
        assert PolicyWorkflowProvider().execute_task("repo", "bad", {}, r_rt, p_rt) == {}
        assert GraphWorkflowProvider().execute_task("repo", "bad", {}, r_rt, p_rt) == {}
        assert CompilerWorkflowProvider().execute_task("repo", "bad", {}, r_rt, p_rt) == {}
        assert ReportWorkflowProvider().execute_task("repo", "bad", {}, r_rt, p_rt) == {}

