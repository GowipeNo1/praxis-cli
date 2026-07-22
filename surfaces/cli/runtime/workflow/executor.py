"""WorkflowExecutor resolves dependencies and executes tasks sequentially in topological order."""
import time
from typing import Any, Dict, List, Set

from surfaces.cli.runtime.runtime import KnowledgeRuntime
from surfaces.cli.runtime.policy.runtime import PolicyRuntime
from surfaces.cli.runtime.workflow.contracts.workflow_contract import WorkflowContract
from surfaces.cli.runtime.workflow.contracts.task_contract import TaskContract
from surfaces.cli.runtime.workflow.registry import WorkflowRegistry
from surfaces.cli.core.errors import DependencyResolutionError, TaskExecutionError


class WorkflowExecutor:
    def __init__(self, registry: WorkflowRegistry) -> None:
        self._registry = registry

    def execute(
        self,
        repo_name: str,
        workflow: WorkflowContract,
        runtime: KnowledgeRuntime,
        policy_runtime: PolicyRuntime,
    ) -> List[Dict[str, Any]]:
        sorted_tasks = self._topological_sort(workflow.tasks)
        results = []

        for task in sorted_tasks:
            t_start = time.perf_counter()
            try:
                provider = self._registry.get(task.provider)
                res = provider.execute_task(repo_name, task.action, task.parameters, runtime, policy_runtime)
                duration = int((time.perf_counter() - t_start) * 1000)
                
                results.append({
                    "task_id": task.id,
                    "status": "SUCCESS",
                    "duration_ms": duration,
                    "output": res,
                })
            except Exception as e:
                raise TaskExecutionError(f"Task {task.id} execution failed: {e}")

        return results

    def _topological_sort(self, tasks: List[TaskContract]) -> List[TaskContract]:
        adj: Dict[str, List[str]] = {t.id: [] for t in tasks}
        task_map: Dict[str, TaskContract] = {t.id: t for t in tasks}
        in_degree: Dict[str, int] = {t.id: 0 for t in tasks}

        for t in tasks:
            for dep in t.depends_on:
                if dep not in adj:
                    raise DependencyResolutionError(f"Task {t.id} depends on missing task {dep}")
                # Edge: dep -> t.id (dep must finish before t.id starts)
                adj[dep].append(t.id)
                in_degree[t.id] += 1

        # Queue nodes with zero in-degree
        queue = [tid for tid, deg in in_degree.items() if deg == 0]
        ordered = []

        while queue:
            # Stably sort queue to ensure deterministic tie-breaking
            queue.sort()
            curr = queue.pop(0)
            ordered.append(task_map[curr])

            for neighbor in adj[curr]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(ordered) != len(tasks):
            raise DependencyResolutionError("Cyclic dependency detected in workflow DAG")

        return ordered
