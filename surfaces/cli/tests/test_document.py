"""Tests for DocumentStore, DocumentService, and DocumentContract — Sprint 34."""
import json
import pytest
import subprocess
from pathlib import Path
from unittest.mock import patch

from surfaces.cli.runtime.contracts.document_contract import DocumentContract
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.contracts.scan_manifest_contract import ScanManifestContract
from surfaces.cli.runtime.document.document_store import DocumentStore
from surfaces.cli.runtime.scanner.manifest import ManifestStore
from surfaces.cli.runtime.services.document_service import DocumentService
from surfaces.cli.runtime.parser.registry import build_default_registry
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.errors import (
    DocumentBuildError, RepositoryNotFoundError, ManifestError,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def make_doc(
    path: str = "src/main.py",
    language: str = "python",
    repo: str = "backend",
    workspace: str = "default",
) -> DocumentContract:
    return DocumentContract(
        id="test-id", workspace=workspace, repository=repo, path=path,
        language=language, mime_type="text/x-python", parser="source",
        encoding="utf-8", checksum="a" * 64, size=100,
        modified_at="2026-07-19T00:00:00+00:00",
        text="x = 1\n", metadata={"lines": 1},
    )


def make_file_contract(path: str, language: str = "python") -> FileContract:
    return FileContract(
        path=path, language=language, sha256="a" * 64,
        size=100, modified_at="2026-07-19T00:00:00+00:00", ignored=False,
    )


def make_scan_manifest(repo: str, files) -> ScanManifestContract:
    return ScanManifestContract(
        repository=repo, scan_version="1.0",
        generated_at="2026-07-19T00:00:00+00:00",
        files=files, total_files=len(files),
        total_size=sum(f.size for f in files),
        languages={},
    )


def register_repo(repo_repository, name, path, enabled=True):
    contract = RepositoryContract(
        id=name, name=name, path=str(path), branch="main", remote=None,
        registered_at="2026-01-01T00:00:00+00:00",
        last_sync="2026-01-01T00:00:00+00:00",
        status="healthy", enabled=enabled,
    )
    repo_repository.register(contract)


def setup_service(tmp_path):
    repo_dir      = tmp_path / "repositories"
    scanner_dir   = repo_dir / "scanner"
    documents_dir = repo_dir / "documents"
    repo_repo     = RepositoryRepository(repo_dir)
    mstore        = ManifestStore(scanner_dir)
    dstore        = DocumentStore(documents_dir)
    registry      = build_default_registry()
    svc = DocumentService(repo_repo, mstore, dstore, registry, "default")
    return svc, repo_repo, mstore, dstore


# ── DocumentContract ──────────────────────────────────────────────────────────

class TestDocumentContract:
    def test_to_from_dict_roundtrip(self):
        doc = make_doc()
        assert DocumentContract.from_dict(doc.to_dict()) == doc

    def test_reserved_fields_default_zero(self):
        doc = make_doc()
        assert doc.chunk_count == 0
        assert doc.claim_count == 0
        assert doc.embedding_count == 0
        assert doc.graph_node_count == 0
        assert doc.token_count == 0

    def test_reserved_fields_preserved_in_roundtrip(self):
        doc = make_doc()
        doc.chunk_count = 42
        doc.token_count = 1000
        rebuilt = DocumentContract.from_dict(doc.to_dict())
        assert rebuilt.chunk_count == 42
        assert rebuilt.token_count == 1000

    def test_metadata_dict_roundtrip(self):
        doc = make_doc()
        doc.metadata = {"headings": 5, "code_blocks": 2}
        rebuilt = DocumentContract.from_dict(doc.to_dict())
        assert rebuilt.metadata["headings"] == 5

    def test_to_dict_has_all_fields(self):
        doc = make_doc()
        d = doc.to_dict()
        for field in ("id", "workspace", "repository", "path", "language",
                      "mime_type", "parser", "encoding", "checksum",
                      "size", "modified_at", "text", "metadata"):
            assert field in d


# ── DocumentStore ─────────────────────────────────────────────────────────────

class TestDocumentStore:
    def test_save_and_load(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        docs = [make_doc()]
        store.save("backend", docs)
        loaded = store.load("backend")
        assert len(loaded) == 1
        assert loaded[0].path == "src/main.py"

    def test_exists_true_after_save(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        store.save("repo", [make_doc()])
        assert store.exists("repo")

    def test_exists_false_before_save(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        assert not store.exists("ghost")

    def test_dir_created_on_save(self, tmp_path):
        docs_dir = tmp_path / "a" / "b" / "docs"
        store = DocumentStore(docs_dir)
        store.save("r", [])
        assert docs_dir.exists()

    def test_filename_is_lowercased(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        store.save("MyRepo", [make_doc(repo="MyRepo")])
        assert (tmp_path / "docs" / "myrepo.json").exists()

    def test_load_missing_raises(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        with pytest.raises(DocumentBuildError, match="No documents"):
            store.load("ghost")

    def test_corrupted_store_raises(self, tmp_path):
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir()
        (docs_dir / "bad.json").write_text("not json", encoding="utf-8")
        store = DocumentStore(docs_dir)
        with pytest.raises(DocumentBuildError, match="Corrupted"):
            store.load("bad")

    def test_delete_removes_file(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        store.save("r", [make_doc()])
        store.delete("r")
        assert not store.exists("r")

    def test_delete_nonexistent_ok(self, tmp_path):
        DocumentStore(tmp_path / "docs").delete("ghost")

    def test_save_overwrites(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        store.save("r", [make_doc("a.py")])
        store.save("r", [make_doc("b.py"), make_doc("c.py")])
        loaded = store.load("r")
        assert len(loaded) == 2

    def test_read_failure_raises(self, tmp_path):
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir()
        (docs_dir / "repo.json").write_text("{}", encoding="utf-8")
        store = DocumentStore(docs_dir)
        with patch("builtins.open", side_effect=IOError("perm")):
            with pytest.raises(DocumentBuildError):
                store.load("repo")

    def test_write_failure_raises(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        with patch("builtins.open", side_effect=IOError("disk full")):
            with pytest.raises(DocumentBuildError):
                store.save("r", [make_doc()])

    def test_multiple_docs_round_trip(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        docs = [make_doc(f"file{i}.py") for i in range(10)]
        store.save("r", docs)
        loaded = store.load("r")
        assert len(loaded) == 10

    def test_delete_io_error(self, tmp_path):
        store = DocumentStore(tmp_path / "docs")
        store.save("repo", [])
        original_unlink = Path.unlink
        def failing_unlink(self_path, *args, **kwargs):
            if self_path.name == "repo.json":
                raise OSError("simulated OS error")
            return original_unlink(self_path, *args, **kwargs)
        with patch.object(Path, "unlink", failing_unlink):
            with pytest.raises(DocumentBuildError):
                store.delete("repo")



# ── DocumentService ───────────────────────────────────────────────────────────

class TestDocumentService:
    def _make_repo_with_files(self, tmp_path, repo_name="backend"):
        repo_path = tmp_path / repo_name
        repo_path.mkdir(parents=True)
        (repo_path / "main.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
        (repo_path / "README.md").write_text("# Title\n\nText.\n", encoding="utf-8")
        return repo_path

    def test_build_repository(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        repo_path = self._make_repo_with_files(tmp_path)
        register_repo(repo_repo, "backend", repo_path)
        # Write a scan manifest with the test files
        files = [
            make_file_contract("main.py", "python"),
            make_file_contract("README.md", "markdown"),
        ]
        mstore.save(make_scan_manifest("backend", files))
        docs = svc.build_repository("backend")
        assert len(docs) == 2
        assert any(d.language == "python" for d in docs)
        assert any(d.language == "markdown" for d in docs)

    def test_build_repository_unregistered_raises(self, tmp_path):
        svc, _, _, _ = setup_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            svc.build_repository("ghost")

    def test_build_repository_no_manifest_raises(self, tmp_path):
        svc, repo_repo, _, _ = setup_service(tmp_path)
        repo_path = self._make_repo_with_files(tmp_path)
        register_repo(repo_repo, "backend", repo_path)
        with pytest.raises(ManifestError, match="No scan manifest"):
            svc.build_repository("backend")

    def test_build_workspace(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        for name in ("alpha", "beta"):
            rp = tmp_path / name; rp.mkdir()
            (rp / "x.py").write_text("x = 1")
            register_repo(repo_repo, name, rp)
            mstore.save(make_scan_manifest(name, [make_file_contract("x.py")]))
        results = svc.build_workspace()
        assert "alpha" in results and "beta" in results

    def test_build_workspace_skips_repos_without_manifest(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "scanned"; rp.mkdir(); (rp / "x.py").write_text("x")
        rp2 = tmp_path / "not_scanned"; rp2.mkdir(); (rp2 / "y.py").write_text("y")
        register_repo(repo_repo, "scanned", rp)
        register_repo(repo_repo, "not_scanned", rp2)
        mstore.save(make_scan_manifest("scanned", [make_file_contract("x.py")]))
        results = svc.build_workspace()
        assert "scanned" in results
        assert "not_scanned" not in results

    def test_list_documents(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir(); (rp / "a.py").write_text("x")
        register_repo(repo_repo, "backend", rp)
        mstore.save(make_scan_manifest("backend", [make_file_contract("a.py")]))
        svc.build_repository("backend")
        docs = svc.list_documents("backend")
        assert len(docs) == 1

    def test_list_documents_no_build_raises(self, tmp_path):
        svc, _, _, _ = setup_service(tmp_path)
        with pytest.raises(DocumentBuildError, match="No documents"):
            svc.list_documents("ghost")

    def test_show_document_by_path(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir(); (rp / "main.py").write_text("x = 1")
        register_repo(repo_repo, "backend", rp)
        mstore.save(make_scan_manifest("backend", [make_file_contract("main.py")]))
        svc.build_repository("backend")
        doc = svc.show_document("backend", "main.py")
        assert doc.path == "main.py"

    def test_show_document_not_found_raises(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir(); (rp / "main.py").write_text("x")
        register_repo(repo_repo, "backend", rp)
        mstore.save(make_scan_manifest("backend", [make_file_contract("main.py")]))
        svc.build_repository("backend")
        with pytest.raises(DocumentBuildError, match="No document found"):
            svc.show_document("backend", "missing.py")

    def test_refresh_repository_rebuilds(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        (rp / "a.py").write_text("x = 1")
        register_repo(repo_repo, "backend", rp)
        mstore.save(make_scan_manifest("backend", [make_file_contract("a.py")]))
        svc.build_repository("backend")
        # Modify the manifest to add a new file
        (rp / "b.py").write_text("y = 2")
        mstore.save(make_scan_manifest("backend", [
            make_file_contract("a.py"),
            make_file_contract("b.py"),
        ]))
        docs = svc.refresh_repository("backend")
        assert len(docs) == 2

    def test_build_skips_parser_errors(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir()
        (rp / "main.py").write_text("x = 1")
        (rp / "broken.py").write_text("y = 2")
        register_repo(repo_repo, "backend", rp)
        files = [make_file_contract("main.py"), make_file_contract("broken.py")]
        mstore.save(make_scan_manifest("backend", files))
        from surfaces.cli.core.errors import EncodingError
        original_parse = svc._registry.resolve("python").parse
        call_count = []
        def patched_parse(path, fc, ws, repo):
            call_count.append(fc.path)
            if fc.path == "broken.py":
                raise EncodingError("simulated encoding failure")
            return original_parse(path, fc, ws, repo)
        with patch.object(svc._registry.resolve("python"), "parse", patched_parse):
            docs = svc.build_repository("backend")
        assert any(d.path == "main.py" for d in docs)
        assert not any(d.path == "broken.py" for d in docs)

    def test_documents_have_workspace_name(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir(); (rp / "x.py").write_text("x")
        register_repo(repo_repo, "backend", rp)
        mstore.save(make_scan_manifest("backend", [make_file_contract("x.py")]))
        docs = svc.build_repository("backend")
        assert all(d.workspace == "default" for d in docs)

    def test_documents_have_repository_name(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "core"; rp.mkdir(); (rp / "x.py").write_text("x")
        register_repo(repo_repo, "core", rp)
        mstore.save(make_scan_manifest("core", [make_file_contract("x.py")]))
        docs = svc.build_repository("core")
        assert all(d.repository == "core" for d in docs)

    def test_documents_have_deterministic_ids(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "backend"; rp.mkdir(); (rp / "x.py").write_text("x")
        register_repo(repo_repo, "backend", rp)
        mstore.save(make_scan_manifest("backend", [make_file_contract("x.py")]))
        docs1 = svc.build_repository("backend")
        docs2 = svc.build_repository("backend")
        assert docs1[0].id == docs2[0].id

    def test_get_build_status_no_repos(self, tmp_path):
        svc, _, _, _ = setup_service(tmp_path)
        assert svc.get_build_status() == []

    def test_get_build_status_after_build(self, tmp_path):
        svc, repo_repo, mstore, _ = setup_service(tmp_path)
        rp = tmp_path / "core"; rp.mkdir(); (rp / "x.py").write_text("x")
        register_repo(repo_repo, "core", rp)
        mstore.save(make_scan_manifest("core", [make_file_contract("x.py")]))
        statuses = svc.get_build_status()
        assert not statuses[0]["built"]
        svc.build_repository("core")
        statuses = svc.get_build_status()
        assert statuses[0]["built"]
        assert statuses[0]["document_count"] == 1

    def test_get_build_status_corrupted_shows_none(self, tmp_path):
        svc, repo_repo, mstore, dstore = setup_service(tmp_path)
        rp = tmp_path / "core"; rp.mkdir(); (rp / "x.py").write_text("x")
        register_repo(repo_repo, "core", rp)
        mstore.save(make_scan_manifest("core", [make_file_contract("x.py")]))
        svc.build_repository("core")
        (dstore.documents_dir / "core.json").write_text("broken", encoding="utf-8")
        statuses = svc.get_build_status()
        entry = next(s for s in statuses if s["name"] == "core")
        assert entry["document_count"] is None
