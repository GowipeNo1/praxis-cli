"""Tests for ChunkService, ChunkStore, and CLI commands — Sprint 35."""
import pytest
from pathlib import Path

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.document.document_store import DocumentStore
from surfaces.cli.runtime.chunk.chunk_store import ChunkStore
from surfaces.cli.runtime.chunk.registry import build_default_registry
from surfaces.cli.runtime.services.chunk_service import ChunkService
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.contracts.repository_contract import RepositoryContract


def make_doc(path="src/main.py", lang="python") -> DocumentContract:
    return DocumentContract(
        id="doc-id", workspace="default", repository="backend", path=path,
        language=lang, mime_type="text/x-python", parser="source",
        encoding="utf-8", checksum="hash", size=20,
        modified_at="2026-01-01", text="def hello():\n    pass\n", metadata={},
    )


def register_repo(repo_repository, name, path):
    contract = RepositoryContract(
        id=name, name=name, path=str(path), branch="main", remote=None,
        registered_at="2026-01-01T00:00:00+00:00",
        last_sync="2026-01-01T00:00:00+00:00",
        status="healthy", enabled=True,
    )
    repo_repository.register(contract)


def setup_service(tmp_path):
    repo_dir      = tmp_path / "repositories"
    repo_repo     = RepositoryRepository(repo_dir)
    doc_store     = DocumentStore(repo_dir / "documents")
    chunk_store   = ChunkStore(repo_dir / "chunks")
    registry      = build_default_registry()
    svc = ChunkService(repo_repo, doc_store, chunk_store, registry)
    return svc, repo_repo, doc_store, chunk_store


class TestChunkStore:
    def test_save_and_load(self, tmp_path):
        store = ChunkStore(tmp_path / "chunks")
        chunk = ChunkContract(
            id="c1", document_id="d1", workspace="ws", repository="repo",
            path="a.py", language="python", index=0, start_line=1, end_line=5,
            checksum="sum", text="def f(): pass", metadata={},
        )
        store.save("repo", [chunk])
        loaded = store.load("repo")
        assert len(loaded) == 1
        assert loaded[0].id == "c1"

    def test_save_io_error(self, tmp_path):
        from unittest.mock import patch
        from surfaces.cli.core.errors import ChunkBuildError
        store = ChunkStore(tmp_path / "chunks")
        with patch("builtins.open", side_effect=IOError("write fail")):
            with pytest.raises(ChunkBuildError):
                store.save("repo", [])

    def test_load_not_found_raises(self, tmp_path):
        from surfaces.cli.core.errors import ChunkBuildError
        store = ChunkStore(tmp_path / "chunks")
        with pytest.raises(ChunkBuildError, match="No chunks"):
            store.load("ghost")

    def test_load_corrupted_json_raises(self, tmp_path):
        from surfaces.cli.core.errors import ChunkBuildError
        store = ChunkStore(tmp_path / "chunks")
        store.chunks_dir.mkdir(parents=True, exist_ok=True)
        (store.chunks_dir / "bad.json").write_text("bad json", encoding="utf-8")
        with pytest.raises(ChunkBuildError, match="Corrupted"):
            store.load("bad")

    def test_load_io_error_raises(self, tmp_path):
        from unittest.mock import patch
        from surfaces.cli.core.errors import ChunkBuildError
        store = ChunkStore(tmp_path / "chunks")
        store.chunks_dir.mkdir(parents=True, exist_ok=True)
        (store.chunks_dir / "r.json").write_text("{}", encoding="utf-8")
        with patch("builtins.open", side_effect=IOError("read fail")):
            with pytest.raises(ChunkBuildError):
                store.load("r")

    def test_delete_removes_file(self, tmp_path):
        store = ChunkStore(tmp_path / "chunks")
        chunk = ChunkContract(
            id="c1", document_id="d1", workspace="ws", repository="repo",
            path="a.py", language="python", index=0, start_line=1, end_line=5,
            checksum="sum", text="def f(): pass", metadata={},
        )
        store.save("repo", [chunk])
        assert store.exists("repo")
        store.delete("repo")
        assert not store.exists("repo")

    def test_delete_nonexistent_does_not_raise(self, tmp_path):
        store = ChunkStore(tmp_path / "chunks")
        store.delete("ghost")  # should not raise

    def test_delete_io_error_raises(self, tmp_path):
        from unittest.mock import patch
        from surfaces.cli.core.errors import ChunkBuildError
        store = ChunkStore(tmp_path / "chunks")
        chunk = ChunkContract(
            id="c1", document_id="d1", workspace="ws", repository="repo",
            path="a.py", language="python", index=0, start_line=1, end_line=5,
            checksum="sum", text="def f(): pass", metadata={},
        )
        store.save("repo", [chunk])
        with patch("pathlib.Path.unlink", side_effect=OSError("unlink fail")):
            with pytest.raises(ChunkBuildError):
                store.delete("repo")


class TestChunkService:
    def test_build_repository(self, tmp_path):
        svc, repo_repo, doc_store, chunk_store = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        doc_store.save("backend", [make_doc()])
        chunks = svc.build_repository("backend")
        
        assert len(chunks) >= 1
        assert chunk_store.exists("backend")
        
        # Verify parent doc chunk count was updated and saved
        docs = doc_store.load("backend")
        assert docs[0].chunk_count == len(chunks)

    def test_build_unregistered_raises(self, tmp_path):
        from surfaces.cli.core.errors import RepositoryNotFoundError
        svc, _, _, _ = setup_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            svc.build_repository("ghost")

    def test_build_no_documents_raises(self, tmp_path):
        from surfaces.cli.core.errors import DocumentBuildError
        svc, repo_repo, _, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        with pytest.raises(DocumentBuildError):
            svc.build_repository("backend")

    def test_build_chunker_error_sets_zero_chunks(self, tmp_path):
        from unittest.mock import patch
        from surfaces.cli.runtime.chunk.providers.source import SourceChunker
        from surfaces.cli.core.errors import ChunkError
        svc, repo_repo, doc_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        
        doc_store.save("backend", [make_doc()])
        
        def failing_chunk(*args, **kwargs):
            raise ChunkError("failing chunker")
            
        with patch.object(SourceChunker, "chunk", failing_chunk):
            chunks = svc.build_repository("backend")
        assert len(chunks) == 0
        docs = doc_store.load("backend")
        assert docs[0].chunk_count == 0

    def test_build_workspace(self, tmp_path):
        svc, repo_repo, doc_store, _ = setup_service(tmp_path)
        rp1 = tmp_path / "repo1"; rp1.mkdir()
        rp2 = tmp_path / "repo2"; rp2.mkdir()
        register_repo(repo_repo, "repo1", rp1)
        register_repo(repo_repo, "repo2", rp2)
        
        doc_store.save("repo1", [make_doc()])
        doc_store.save("repo2", [make_doc()])
        
        results = svc.build_workspace()
        assert "repo1" in results and "repo2" in results
        assert len(results["repo1"]) >= 1

    def test_build_workspace_skips_errors(self, tmp_path):
        from unittest.mock import patch
        from surfaces.cli.core.errors import ChunkBuildError
        svc, repo_repo, doc_store, _ = setup_service(tmp_path)
        rp1 = tmp_path / "repo1"; rp1.mkdir()
        rp2 = tmp_path / "repo2"; rp2.mkdir()
        register_repo(repo_repo, "repo1", rp1)
        register_repo(repo_repo, "repo2", rp2)
        
        doc_store.save("repo1", [make_doc()])
        doc_store.save("repo2", [make_doc()])
        
        original_build = svc.build_repository
        def patched_build(name):
            if name == "repo2":
                raise ChunkBuildError("forced build failure")
            return original_build(name)
            
        with patch.object(svc, "build_repository", patched_build):
            results = svc.build_workspace()
        assert "repo1" in results
        assert "repo2" not in results

    def test_list_chunks_missing_raises(self, tmp_path):
        from surfaces.cli.core.errors import ChunkBuildError
        svc, _, _, _ = setup_service(tmp_path)
        with pytest.raises(ChunkBuildError):
            svc.list_chunks("ghost")

    def test_list_chunks_success(self, tmp_path):
        svc, repo_repo, doc_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        doc_store.save("backend", [make_doc()])
        svc.build_repository("backend")
        chunks = svc.list_chunks("backend")
        assert len(chunks) >= 1

    def test_refresh_repository(self, tmp_path):
        svc, repo_repo, doc_store, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        register_repo(repo_repo, "backend", rp)
        doc_store.save("backend", [make_doc()])
        chunks1 = svc.build_repository("backend")
        chunks2 = svc.refresh_repository("backend")
        assert len(chunks1) == len(chunks2)

