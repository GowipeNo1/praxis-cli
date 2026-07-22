"""WorkflowRegistry registers provider-based workflow tasks."""
from typing import Dict

from surfaces.cli.runtime.workflow.provider import WorkflowProvider


class WorkflowRegistry:
    def __init__(self) -> None:
        self._providers: Dict[str, WorkflowProvider] = {}

    def register(self, provider: WorkflowProvider) -> None:
        self._providers[provider.provider_name] = provider

    def get(self, name: str) -> WorkflowProvider:
        if name not in self._providers:
            raise KeyError(f"Workflow provider not registered: {name}")
        return self._providers[name]


def build_default_registry() -> WorkflowRegistry:
    from surfaces.cli.runtime.workflow.providers.retrieval import RetrievalWorkflowProvider
    from surfaces.cli.runtime.workflow.providers.policy import PolicyWorkflowProvider
    from surfaces.cli.runtime.workflow.providers.graph import GraphWorkflowProvider
    from surfaces.cli.runtime.workflow.providers.compiler import CompilerWorkflowProvider
    from surfaces.cli.runtime.workflow.providers.report import ReportWorkflowProvider

    reg = WorkflowRegistry()
    reg.register(RetrievalWorkflowProvider())
    reg.register(PolicyWorkflowProvider())
    reg.register(GraphWorkflowProvider())
    reg.register(CompilerWorkflowProvider())
    reg.register(ReportWorkflowProvider())
    return reg
