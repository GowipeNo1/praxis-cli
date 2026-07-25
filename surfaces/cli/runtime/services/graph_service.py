"""
GraphService — handles compilation skip checks, manifest files, reports, and persistence.
"""
from surfaces.cli.core.paths import flatten_repo_slug
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.runtime.services.compiler_service import CompilerService
from surfaces.cli.runtime.graph.contracts.graph_contract import GraphContract
from surfaces.cli.runtime.graph.contracts.graph_manifest import GraphManifest
from surfaces.cli.runtime.graph.builder import GraphBuilder
from surfaces.cli.runtime.graph.registry import build_default_registry
from surfaces.cli.core.errors import (
    RepositoryNotFoundError,
    CompilerBuildError,
    GraphValidationError,
    GraphIntegrityError,
)


class GraphService:
    def __init__(
        self,
        repo_repository: RepositoryRepository,
        compiler_service: CompilerService,
        graph_dir: Path,
        workspace_name: str,
    ) -> None:
        self._repo_repository = repo_repository
        self._compiler_service = compiler_service
        self._graph_dir = graph_dir
        self._workspace = workspace_name
        self._registry = build_default_registry()
        self._builder = GraphBuilder(self._registry)

    def _graph_path(self, repo_name: str) -> Path:
        return self._graph_dir / f"{flatten_repo_slug(repo_name)}.json"

    def _manifest_path(self, repo_name: str) -> Path:
        return self._graph_dir / f"{flatten_repo_slug(repo_name)}_graph_manifest.json"

    def _stats_path(self, repo_name: str) -> Path:
        return self._graph_dir / f"{flatten_repo_slug(repo_name)}_graph_statistics.json"

    def exists(self, repo_name: str) -> bool:
        return self._graph_path(repo_name).exists()

    def build_graph(self, repo_name: str, force: bool = False) -> Tuple[GraphContract, bool]:
        """
        Build the Knowledge Graph. Skips building if Knowledge IR checksum matches
        the existing graph manifest checksum (Incremental Graph Build).
        """
        if not self._repo_repository.exists(repo_name):
            raise RepositoryNotFoundError(f"Repository \'{repo_name}\' is not registered.")

        if not self._compiler_service.exists(repo_name):
            raise CompilerBuildError(
                f"No compiled knowledge for \'{repo_name}\'. Run \'praxis compile build {repo_name}\' first."
            )

        # Checksum skip validation
        knowledge_path = self._compiler_service._path(repo_name)
        try:
            knowledge_bytes = knowledge_path.read_bytes()
        except Exception as e:
            raise GraphValidationError(f"Failed to read knowledge file: {e}")
        current_checksum = hashlib.sha256(knowledge_bytes).hexdigest()

        manifest_file = self._manifest_path(repo_name)
        if not force and manifest_file.exists():
            try:
                with open(manifest_file, "r", encoding="utf-8") as fh:
                    existing = GraphManifest.from_dict(json.load(fh))
                if existing.checksum == current_checksum:
                    # Incremental skip!
                    # Load and return existing graph
                    return self.load_graph(repo_name), False
            except Exception:
                pass  # rebuild on manifest error

        # Load compiler elements
        t0 = time.perf_counter()
        entities, claims, relationships = self._compiler_service.load_knowledge(repo_name)

        # Build Graph
        graph = self._builder.build(repo_name, self._workspace, entities, claims, relationships)
        duration_ms = int((time.perf_counter() - t0) * 1000)

        # Save Graph Contract
        self._graph_dir.mkdir(parents=True, exist_ok=True)
        try:
            with open(self._graph_path(repo_name), "w", encoding="utf-8") as fh:
                json.dump(graph.to_dict(), fh, indent=2)
        except (IOError, OSError) as exc:
            raise GraphValidationError(f"Failed to save graph file: {exc}")

        # Save Manifest
        manifest = GraphManifest(
            graph_version="1.0",
            knowledge_version="1.0",
            schema_version="1.0",
            compiled_at=datetime.now(timezone.utc).isoformat(),
            checksum=current_checksum,
            builder_version="1.0",
            node_count=len(graph.nodes),
            edge_count=len(graph.edges),
        )
        try:
            with open(manifest_file, "w", encoding="utf-8") as fh:
                json.dump(manifest.to_dict(), fh, indent=2)
        except Exception as e:
            raise GraphValidationError(f"Failed to write manifest: {e}")

        # Save Statistics
        try:
            with open(self._stats_path(repo_name), "w", encoding="utf-8") as fh:
                json.dump(graph.statistics, fh, indent=2)
        except Exception:
            pass

        return graph, True

    def build_workspace(self) -> Dict[str, GraphContract]:
        results = {}
        for repo in self._repo_repository.list():
            if repo.enabled and self._compiler_service.exists(repo.name):
                try:
                    graph, built = self.build_graph(repo.name)
                    results[repo.name] = graph
                except Exception:
                    pass
        return results

    def load_graph(self, repo_name: str) -> GraphContract:
        target = self._graph_path(repo_name)
        if not target.exists():
            raise GraphValidationError(
                f"No graph built for \'{repo_name}\'. Run \'praxis graph build {repo_name}\' first."
            )
        try:
            with open(target, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return GraphContract.from_dict(data)
        except json.JSONDecodeError as exc:
            raise GraphValidationError(f"Corrupted graph file: {exc}")
        except (IOError, OSError) as exc:
            raise GraphValidationError(f"Failed to read graph file: {exc}")

    def refresh_graph(self, repo_name: str) -> GraphContract:
        graph, _ = self.build_graph(repo_name, force=True)
        return graph

    def delete_graph(self, repo_name: str) -> None:
        for path in (self._graph_path(repo_name), self._manifest_path(repo_name), self._stats_path(repo_name)):
            if path.exists():
                try:
                    path.unlink()
                except (IOError, OSError):
                    pass
