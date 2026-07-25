from surfaces.cli.core.context import ApplicationContext
from surfaces.cli.services.config_service import ConfigService
from surfaces.cli.services.doctor_service import DoctorService
from surfaces.cli.services.update_service import UpdateService

class Container:
    def __init__(self, context: ApplicationContext):
        self.context = context

    def get_config_service(self) -> ConfigService:
        return ConfigService(self.context.config_provider)

    def get_doctor_service(self) -> DoctorService:
        return DoctorService(self.context.config_provider, self.context.workspace_dir.parent)

    def get_update_service(self) -> UpdateService:
        return UpdateService()

    def get_telemetry_service(self):
        """Local-only operational counters (skill reads, builds). Never
        transmitted — see ADR-0008. Opt out with `praxis config set telemetry
        off` or PRAXIS_TELEMETRY=0."""
        from surfaces.cli.services.telemetry_service import TelemetryService
        return TelemetryService()

    def get_history_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.runtime.services.history_service import HistoryService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        review_dir = repo_dir / "history"
        repo_repository = RepositoryRepository(repo_dir)
        return HistoryService(repo_repository, review_dir)

    def get_workspace_service(self):
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        return WorkspaceService(self.context.config_provider, ws_repo)

    def get_repository_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.services.repository_service import RepositoryService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        # Resolve active workspace to scope the repository registry
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        repo_repository = RepositoryRepository(repo_dir)
        return RepositoryService(repo_repository)

    def get_scanner_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.runtime.scanner.manifest import ManifestStore
        from surfaces.cli.runtime.services.scanner_service import ScannerService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        scanner_dir = repo_dir / "scanner"
        repo_repository = RepositoryRepository(repo_dir)
        manifest_store = ManifestStore(scanner_dir)
        return ScannerService(repo_repository, manifest_store)

    def get_scan_service(self):
        return self.get_scanner_service()


    def get_document_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.runtime.scanner.manifest import ManifestStore
        from surfaces.cli.runtime.document.document_store import DocumentStore
        from surfaces.cli.runtime.parser.registry import build_default_registry
        from surfaces.cli.runtime.services.document_service import DocumentService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        scanner_dir = repo_dir / "scanner"
        documents_dir = repo_dir / "documents"
        repo_repository = RepositoryRepository(repo_dir)
        manifest_store = ManifestStore(scanner_dir)
        document_store = DocumentStore(documents_dir)
        registry = build_default_registry()
        return DocumentService(repo_repository, manifest_store, document_store, registry, active)

    def get_chunk_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.runtime.document.document_store import DocumentStore
        from surfaces.cli.runtime.chunk.chunk_store import ChunkStore
        from surfaces.cli.runtime.chunk.registry import build_default_registry
        from surfaces.cli.runtime.services.chunk_service import ChunkService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        documents_dir = repo_dir / "documents"
        chunks_dir = repo_dir / "chunks"
        repo_repository = RepositoryRepository(repo_dir)
        document_store = DocumentStore(documents_dir)
        chunk_store = ChunkStore(chunks_dir)
        registry = build_default_registry()
        return ChunkService(repo_repository, document_store, chunk_store, registry)

    def get_compiler_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.runtime.chunk.chunk_store import ChunkStore
        from surfaces.cli.runtime.compiler.registry import build_default_registry
        from surfaces.cli.runtime.services.compiler_service import CompilerService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        chunks_dir = repo_dir / "chunks"
        knowledge_dir = repo_dir / "knowledge"
        repo_repository = RepositoryRepository(repo_dir)
        chunk_store = ChunkStore(chunks_dir)
        registry = build_default_registry()
        return CompilerService(repo_repository, chunk_store, registry, knowledge_dir, active)

    def get_active_workspace_name(self) -> str:
        """The real active workspace (PRAXIS_WORKSPACE > local .praxis pin >
        global config), so `status` shows what `workspace use` actually set."""
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        return WorkspaceService(self.context.config_provider, ws_repo).get_active_workspace()

    def get_brain_export_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.runtime.services.brain_export_service import BrainExportService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        try:
            ws = ws_service.show_workspace(active)
            workspace_id, workspace_name = ws.id, ws.name
        except Exception:
            workspace_id = workspace_name = active

        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        # Write the brain where the reader looks (get_brain_dir: PRAXIS_BRAIN_DIR
        # else ~/.praxis/brain). Previously this exported to a per-workspace path
        # (workspaces/<active>/brain) that status/inspect/push/pull never read —
        # a build then a push/status silently disagreed unless PRAXIS_BRAIN_DIR
        # happened to be set. One brain dir, writer and reader in sync.
        brain_dir = self.get_brain_dir()
        repo_repository = RepositoryRepository(repo_dir)
        compiler_service = self.get_compiler_service()
        history_service = self.get_history_service()
        return BrainExportService(
            repo_repository, compiler_service, history_service,
            brain_dir, workspace_id, workspace_name,
        )

    def get_brain_store(self):
        from surfaces.cli.services.github_brain_store import GitHubBrainStore
        return GitHubBrainStore(self._identity_data_dir())

    def get_github_app_config_service(self):
        from surfaces.cli.services.github_app_config import GitHubAppConfigService
        return GitHubAppConfigService(self._identity_data_dir())

    def get_praxis_api_client(self):
        from surfaces.cli.services.praxis_api_client import PraxisAPIClient
        return PraxisAPIClient(self._identity_data_dir())

    def _identity_data_dir(self) -> "Path":
        data_dir = getattr(self.context, "workspace_dir", None)
        if data_dir is None:
            from surfaces.cli.core.paths import get_workspace_dir
            data_dir = get_workspace_dir()
        return data_dir

    def get_brain_dir(self) -> "Path":
        # Serve the brain that `praxis build` (the compiler) produces. Honor
        # PRAXIS_BRAIN_DIR, else default to ~/.praxis/brain. Repoints the client
        # off the donor's per-workspace layout onto the compiler's output.
        import os
        from pathlib import Path as _Path
        override = os.environ.get("PRAXIS_BRAIN_DIR")
        if override:
            return _Path(override).expanduser()
        from surfaces.cli.core.paths import get_praxis_dir
        return get_praxis_dir() / "brain"

    def get_index_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.runtime.index.manager import IndexManager
        from surfaces.cli.runtime.index.providers.vector import VectorProvider
        from surfaces.cli.runtime.index.providers.keyword import KeywordProvider
        from surfaces.cli.runtime.index.providers.symbol import SymbolProvider
        from surfaces.cli.runtime.index.providers.metadata import MetadataProvider
        from surfaces.cli.runtime.services.index_service import IndexService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        indexes_dir = repo_dir / "indexes"
        repo_repository = RepositoryRepository(repo_dir)
        compiler_service = self.get_compiler_service()
        
        manager = IndexManager()
        manager.register(VectorProvider(indexes_dir / "vector"))
        manager.register(KeywordProvider(indexes_dir / "keyword"))
        manager.register(SymbolProvider(indexes_dir / "symbol"))
        manager.register(MetadataProvider(indexes_dir / "metadata"))
        
        return IndexService(repo_repository, compiler_service, manager, indexes_dir, active)

    def get_graph_service(self):
        from surfaces.cli.core.repository import RepositoryRepository
        from surfaces.cli.runtime.services.graph_service import GraphService
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        graph_dir = repo_dir / "graph"
        repo_repository = RepositoryRepository(repo_dir)
        compiler_service = self.get_compiler_service()
        return GraphService(repo_repository, compiler_service, graph_dir, active)

    def get_knowledge_runtime(self):
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.runtime.services.retrieval_service import RetrievalService
        from surfaces.cli.runtime.runtime import KnowledgeRuntime
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        repo_dir = workspaces_root / active.lower() / "repositories"
        retrieval_dir = repo_dir / "retrieval"
        index_svc = self.get_index_service()
        graph_svc = self.get_graph_service()
        retrieval_svc = RetrievalService(index_svc, graph_svc, retrieval_dir, active)
        return KnowledgeRuntime(retrieval_svc, index_svc, graph_svc)

    def get_policy_service(self):
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.runtime.services.policy_service import PolicyService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        workspace_dir = workspaces_root / active.lower()
        runtime = self.get_knowledge_runtime()
        return PolicyService(runtime, workspace_dir)

    def get_policy_runtime(self):
        from surfaces.cli.runtime.policy.runtime import PolicyRuntime
        service = self.get_policy_service()
        return PolicyRuntime(service)

    def get_workflow_service(self):
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.runtime.services.workflow_service import WorkflowService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        workspace_dir = workspaces_root / active.lower()
        runtime = self.get_knowledge_runtime()
        policy_runtime = self.get_policy_runtime()
        return WorkflowService(runtime, policy_runtime, workspace_dir)

    def get_workflow_runtime(self):
        from surfaces.cli.runtime.workflow.runtime import WorkflowRuntime
        service = self.get_workflow_service()
        return WorkflowRuntime(service)

    def get_event_service(self):
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.runtime.services.event_service import EventService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        workspace_dir = workspaces_root / active.lower()
        return EventService(workspace_dir)

    def get_event_runtime(self):
        from surfaces.cli.runtime.event.runtime import EventRuntime
        service = self.get_event_service()
        return EventRuntime(service)

    def get_memory_service(self):
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.runtime.services.memory_service import MemoryService
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        workspace_dir = workspaces_root / active.lower()
        return MemoryService(workspace_dir, active)

    def get_memory_runtime(self):
        from surfaces.cli.runtime.memory.runtime import MemoryRuntime
        service = self.get_memory_service()
        return MemoryRuntime(service)

    def get_context_service(self):
        from surfaces.cli.core.workspace import WorkspaceRepository
        from surfaces.cli.services.workspace_service import WorkspaceService
        from surfaces.cli.runtime.services.context_service import ContextService
        from surfaces.cli.runtime.event.stores.event_store import EventStore
        ws_repo = WorkspaceRepository(self.context.workspace_dir.parent / "workspaces")
        ws_service = WorkspaceService(self.context.config_provider, ws_repo)
        active = ws_service.get_active_workspace()
        workspaces_root = self.context.workspace_dir.parent / "workspaces"
        workspace_dir = workspaces_root / active.lower()
        knowledge_runtime = self.get_knowledge_runtime()
        memory_runtime = self.get_memory_runtime()
        memory_service = self.get_memory_service()
        policy_runtime = self.get_policy_runtime()
        workflow_service = self.get_workflow_service()
        event_store = EventStore(workspace_dir)
        return ContextService(
            knowledge_runtime=knowledge_runtime,
            memory_runtime=memory_runtime,
            policy_runtime=policy_runtime,
            workflow_service=workflow_service,
            event_store=event_store,
            workspace=active,
            memory_service=memory_service,
        )

    def get_context_runtime(self):
        from surfaces.cli.runtime.context.runtime import ContextRuntime
        service = self.get_context_service()
        return ContextRuntime(service)

    def get_connector_runtime(self):
        from surfaces.cli.runtime.connector.runtime import ConnectorRuntime
        from surfaces.cli.runtime.services.connector_service import ConnectorService
        context_runtime = self.get_context_runtime()
        memory_service = self.get_memory_service()
        service = ConnectorService(
            context_runtime=context_runtime,
            memory_service=memory_service,
        )
        return ConnectorRuntime(service)

    def get_response_runtime(self):
        from surfaces.cli.runtime.response.runtime import ResponseRuntime
        from surfaces.cli.runtime.services.response_service import ResponseService
        connector_runtime = self.get_connector_runtime()
        memory_service = self.get_memory_service()
        service = ResponseService(
            connector_runtime=connector_runtime,
            memory_service=memory_service,
        )
        return ResponseRuntime(service)









