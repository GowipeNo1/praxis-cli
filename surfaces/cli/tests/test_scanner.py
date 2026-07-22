"""Tests for RepositoryScanner and ScannerService — Sprint 33."""
import subprocess
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from surfaces.cli.runtime.scanner.scanner import RepositoryScanner, _sha256
from surfaces.cli.runtime.scanner.manifest import ManifestStore
from surfaces.cli.runtime.services.scanner_service import ScannerService
from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.errors import (
    RepositoryScanError,
    RepositoryNotFoundError,
    ManifestError,
)


# ── helpers ───────────────────────────────────────────────────────────────────

def init_git_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(path), capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=str(path), capture_output=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(path), capture_output=True)
    (path / "README.md").write_text("# repo", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(path), capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(path), capture_output=True)
    return path


def make_service(tmp_path: Path):
    repo_dir = tmp_path / "repositories"
    repo_repository = RepositoryRepository(repo_dir)
    scanner_dir = repo_dir / "scanner"
    manifest_store = ManifestStore(scanner_dir)
    return ScannerService(repo_repository, manifest_store), repo_repository, manifest_store


def register_repo(repo_repository: RepositoryRepository, name: str, path: Path, enabled: bool = True):
    contract = RepositoryContract(
        id=name, name=name, path=str(path),
        branch="main", remote=None,
        registered_at="2026-01-01T00:00:00+00:00",
        last_sync="2026-01-01T00:00:00+00:00",
        status="healthy", enabled=enabled,
    )
    repo_repository.register(contract)
    return contract


# ── RepositoryScanner unit tests ──────────────────────────────────────────────

class TestRepositoryScanner:
    def test_scan_empty_repo(self, tmp_path):
        repo = tmp_path / "empty"
        repo.mkdir()
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "empty")
        assert manifest.total_files == 0
        assert manifest.total_size == 0
        assert manifest.files == []

    def test_scan_with_python_files(self, tmp_path):
        repo = tmp_path / "project"
        repo.mkdir()
        (repo / "main.py").write_text("print('hello')", encoding="utf-8")
        (repo / "utils.py").write_text("def helper(): pass", encoding="utf-8")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "project")
        assert manifest.total_files == 2
        assert manifest.languages.get("python") == 2

    def test_scan_deterministic_ordering(self, tmp_path):
        repo = tmp_path / "det"
        repo.mkdir()
        for name in ("z.py", "a.py", "m.py"):
            (repo / name).write_text("x = 1", encoding="utf-8")
        scanner = RepositoryScanner()
        m1 = scanner.scan(repo, "det")
        m2 = scanner.scan(repo, "det")
        assert [f.path for f in m1.files] == [f.path for f in m2.files]

    def test_scan_produces_stable_hashes(self, tmp_path):
        repo = tmp_path / "stable"
        repo.mkdir()
        (repo / "code.py").write_text("x = 42", encoding="utf-8")
        scanner = RepositoryScanner()
        m1 = scanner.scan(repo, "stable")
        m2 = scanner.scan(repo, "stable")
        assert m1.files[0].sha256 == m2.files[0].sha256

    def test_scan_skips_binary_files(self, tmp_path):
        repo = tmp_path / "mixed"
        repo.mkdir()
        (repo / "code.py").write_text("x = 1", encoding="utf-8")
        (repo / "image.bin").write_bytes(b"\x00binary\x00data")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "mixed")
        paths = [f.path for f in manifest.files]
        assert "code.py" in paths
        assert "image.bin" not in paths

    def test_scan_respects_default_ignored_dirs(self, tmp_path):
        repo = tmp_path / "proj"
        repo.mkdir()
        (repo / "src").mkdir()
        (repo / "src" / "main.py").write_text("x = 1")
        nm = repo / "node_modules"
        nm.mkdir()
        (nm / "package.js").write_text("// ignored")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "proj")
        paths = [f.path for f in manifest.files]
        assert any("main.py" in p for p in paths)
        assert not any("node_modules" in p for p in paths)

    def test_scan_respects_gitignore(self, tmp_path):
        repo = tmp_path / "gi"
        repo.mkdir()
        (repo / ".gitignore").write_text("*.log", encoding="utf-8")
        (repo / "app.py").write_text("x = 1")
        (repo / "debug.log").write_text("log data")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "gi")
        paths = [f.path for f in manifest.files]
        assert "app.py" in paths
        assert "debug.log" not in paths

    def test_scan_respects_praxisignore(self, tmp_path):
        repo = tmp_path / "ei"
        repo.mkdir()
        (repo / ".praxisignore").write_text("internal.md", encoding="utf-8")
        (repo / "internal.md").write_text("private")
        (repo / "public.md").write_text("public")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "ei")
        paths = [f.path for f in manifest.files]
        assert "public.md" in paths
        assert "internal.md" not in paths

    def test_scan_nested_directories(self, tmp_path):
        repo = tmp_path / "nested"
        repo.mkdir()
        deep = repo / "a" / "b" / "c"
        deep.mkdir(parents=True)
        (deep / "deep.py").write_text("x = 1")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "nested")
        paths = [f.path for f in manifest.files]
        assert any("deep.py" in p for p in paths)

    def test_scan_counts_multiple_languages(self, tmp_path):
        repo = tmp_path / "poly"
        repo.mkdir()
        (repo / "main.py").write_text("x = 1")
        (repo / "app.ts").write_text("const x = 1;")
        (repo / "query.sql").write_text("SELECT 1;")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "poly")
        assert "python" in manifest.languages
        assert "typescript" in manifest.languages
        assert "sql" in manifest.languages

    def test_scan_calculates_total_size(self, tmp_path):
        repo = tmp_path / "size"
        repo.mkdir()
        content = "x" * 500
        (repo / "a.py").write_text(content, encoding="utf-8")
        (repo / "b.py").write_text(content, encoding="utf-8")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "size")
        assert manifest.total_size == sum(f.size for f in manifest.files)

    def test_scan_files_have_relative_paths(self, tmp_path):
        repo = tmp_path / "relpath"
        repo.mkdir()
        (repo / "src").mkdir()
        (repo / "src" / "code.py").write_text("x = 1")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "relpath")
        paths = [f.path for f in manifest.files]
        assert all(not p.startswith("/") for p in paths)
        assert any("src/code.py" in p for p in paths)

    def test_scan_files_have_sha256(self, tmp_path):
        repo = tmp_path / "hashed"
        repo.mkdir()
        (repo / "f.py").write_text("x = 1")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "hashed")
        assert len(manifest.files[0].sha256) == 64

    def test_scan_files_have_modified_at(self, tmp_path):
        repo = tmp_path / "mtime"
        repo.mkdir()
        (repo / "f.py").write_text("x = 1")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "mtime")
        assert "+" in manifest.files[0].modified_at or "Z" in manifest.files[0].modified_at

    def test_scan_missing_path_raises(self, tmp_path):
        scanner = RepositoryScanner()
        with pytest.raises(RepositoryScanError):
            scanner.scan(tmp_path / "does_not_exist", "repo")

    def test_scan_file_path_raises(self, tmp_path):
        f = tmp_path / "file.txt"
        f.write_text("x")
        scanner = RepositoryScanner()
        with pytest.raises(RepositoryScanError):
            scanner.scan(f, "repo")

    def test_scan_symlink_outside_repo_skipped(self, tmp_path):
        """Symlink pointing outside repo root must not appear in manifest."""
        repo = tmp_path / "sym"
        repo.mkdir()
        external = tmp_path / "external.py"
        external.write_text("x = 1")
        link = repo / "outside.py"
        try:
            link.symlink_to(external)
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks not supported on this platform")
        scanner = RepositoryScanner()
        manifest = scanner.scan(repo, "sym")
        paths = [f.path for f in manifest.files]
        assert "outside.py" not in paths

    def test_scan_unreadable_file_skipped(self, tmp_path):
        repo = tmp_path / "perms"
        repo.mkdir()
        (repo / "good.py").write_text("x = 1")
        (repo / "bad.py").write_text("y = 2")
        scanner = RepositoryScanner()
        original_sha = _sha256
        calls = []
        def selective_sha(path):
            calls.append(path.name)
            if path.name == "bad.py":
                raise RepositoryScanError("perm denied")
            return original_sha(path)
        with patch("surfaces.cli.runtime.scanner.scanner._sha256", selective_sha):
            manifest = scanner.scan(repo, "perms")
        assert "good.py" in [f.path for f in manifest.files]
        assert "bad.py" not in [f.path for f in manifest.files]


# ── ScannerService tests ───────────────────────────────────────────────────────

class TestScannerService:
    def test_scan_registered_repository(self, tmp_path):
        repo_path = tmp_path / "backend"
        repo_path.mkdir()
        (repo_path / "main.py").write_text("x = 1")
        svc, repo_repo, mstore = make_service(tmp_path)
        register_repo(repo_repo, "backend", repo_path)
        manifest = svc.scan_repository("backend")
        assert manifest.repository == "backend"
        assert manifest.total_files >= 1
        assert mstore.exists("backend")

    def test_scan_unregistered_raises(self, tmp_path):
        svc, _, _ = make_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            svc.scan_repository("ghost")

    def test_scan_disabled_repo_raises(self, tmp_path):
        repo_path = tmp_path / "paused"
        repo_path.mkdir()
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "paused", repo_path, enabled=False)
        with pytest.raises(RepositoryScanError, match="disabled"):
            svc.scan_repository("paused")

    def test_scan_workspace_scans_all_enabled(self, tmp_path):
        r1 = tmp_path / "alpha"; r1.mkdir(); (r1 / "a.py").write_text("x")
        r2 = tmp_path / "beta";  r2.mkdir(); (r2 / "b.py").write_text("y")
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "alpha", r1)
        register_repo(repo_repo, "beta", r2)
        results = svc.scan_workspace()
        assert "alpha" in results and "beta" in results

    def test_scan_workspace_skips_disabled(self, tmp_path):
        r1 = tmp_path / "active";   r1.mkdir(); (r1 / "a.py").write_text("x")
        r2 = tmp_path / "inactive"; r2.mkdir(); (r2 / "b.py").write_text("y")
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "active", r1, enabled=True)
        register_repo(repo_repo, "inactive", r2, enabled=False)
        results = svc.scan_workspace()
        assert "active" in results
        assert "inactive" not in results

    def test_load_manifest(self, tmp_path):
        repo_path = tmp_path / "api"
        repo_path.mkdir()
        (repo_path / "routes.py").write_text("x = 1")
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "api", repo_path)
        svc.scan_repository("api")
        loaded = svc.load_manifest("api")
        assert loaded.repository == "api"

    def test_load_manifest_not_found_raises(self, tmp_path):
        svc, _, _ = make_service(tmp_path)
        with pytest.raises(ManifestError):
            svc.load_manifest("ghost")

    def test_get_scan_status_no_repos(self, tmp_path):
        svc, _, _ = make_service(tmp_path)
        assert svc.get_scan_status() == []

    def test_get_scan_status_with_repos(self, tmp_path):
        repo_path = tmp_path / "core"
        repo_path.mkdir()
        (repo_path / "x.py").write_text("x")
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "core", repo_path)
        statuses = svc.get_scan_status()
        assert len(statuses) == 1
        assert statuses[0]["name"] == "core"
        assert not statuses[0]["scanned"]

        svc.scan_repository("core")
        statuses = svc.get_scan_status()
        assert statuses[0]["scanned"]
        assert statuses[0]["files"] >= 1

    def test_detect_changes_added_file(self, tmp_path):
        repo_path = tmp_path / "chg"
        repo_path.mkdir()
        (repo_path / "a.py").write_text("x = 1")
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "chg", repo_path)
        svc.scan_repository("chg")
        (repo_path / "b.py").write_text("y = 2")
        diff = svc.detect_changes("chg")
        assert any("b.py" in p for p in diff["added"])

    def test_detect_changes_removed_file(self, tmp_path):
        repo_path = tmp_path / "rmv"
        repo_path.mkdir()
        (repo_path / "a.py").write_text("x = 1")
        (repo_path / "b.py").write_text("y = 2")
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "rmv", repo_path)
        svc.scan_repository("rmv")
        (repo_path / "b.py").unlink()
        diff = svc.detect_changes("rmv")
        assert any("b.py" in p for p in diff["removed"])

    def test_detect_changes_no_manifest_raises(self, tmp_path):
        svc, _, _ = make_service(tmp_path)
        with pytest.raises(ManifestError):
            svc.detect_changes("ghost")

    def test_scan_workspace_continues_on_error(self, tmp_path):
        """scan_workspace must skip failed repos and return only successes."""
        good = tmp_path / "good"; good.mkdir(); (good / "x.py").write_text("x")
        bad  = tmp_path / "bad";  bad.mkdir()   # no files, path will raise via mock
        svc, repo_repo, _ = make_service(tmp_path)
        register_repo(repo_repo, "good", good)
        register_repo(repo_repo, "bad", bad)
        scanner_orig = svc._scanner.scan
        def patched_scan(path, name):
            if name == "bad":
                raise RepositoryScanError("forced failure")
            return scanner_orig(path, name)
        with patch.object(svc._scanner, "scan", patched_scan):
            results = svc.scan_workspace()
        assert "good" in results
        assert "bad" not in results

    def test_get_scan_status_corrupted_manifest_shows_none(self, tmp_path):
        """status entry gets files=None if manifest exists but is corrupted."""
        repo_path = tmp_path / "corrupt"; repo_path.mkdir(); (repo_path / "a.py").write_text("x")
        svc, repo_repo, manifest_store = make_service(tmp_path)
        register_repo(repo_repo, "corrupt", repo_path)
        svc.scan_repository("corrupt")
        # Corrupt the manifest file
        (manifest_store.scanner_dir / "corrupt.json").write_text("bad json{", encoding="utf-8")
        statuses = svc.get_scan_status()
        entry = next(s for s in statuses if s["name"] == "corrupt")
        assert entry["files"] is None


class TestDiscoveryCoverage:
    """Targeted tests for uncovered discovery.py branches."""

    def test_permission_error_skipped(self, tmp_path):
        """PermissionError on iterdir is silently skipped — lines 35-36."""
        from surfaces.cli.runtime.scanner.discovery import FileDiscovery
        from surfaces.cli.runtime.scanner.ignore import IgnoreResolver
        repo = tmp_path / "r"; repo.mkdir()
        (repo / "ok.py").write_text("x")
        discovery = FileDiscovery()
        ignore = IgnoreResolver(repo)
        original_iterdir = Path.iterdir
        def selective_iterdir(self_path):
            if self_path.name == "sub":
                raise PermissionError("denied")
            return original_iterdir(self_path)
        sub = repo / "sub"; sub.mkdir()
        (sub / "hidden.py").write_text("y")
        with patch.object(Path, "iterdir", selective_iterdir):
            results = discovery.walk(repo, ignore)
        # ok.py should be found; sub/ was skipped gracefully
        assert any("ok.py" in str(p) for p in results)

    def test_symlink_resolve_oserror_skipped(self, tmp_path):
        """Symlinks that raise OSError during resolve are skipped — lines 47-48."""
        from surfaces.cli.runtime.scanner.discovery import FileDiscovery
        from surfaces.cli.runtime.scanner.ignore import IgnoreResolver
        repo = tmp_path / "r"; repo.mkdir()
        (repo / "real.py").write_text("x")
        link = repo / "broken_link.py"
        try:
            link.symlink_to("/non/existent/target")
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks not supported")
        discovery = FileDiscovery()
        ignore = IgnoreResolver(repo)
        original_resolve = Path.resolve
        def failing_resolve(self_path, **kwargs):
            if self_path.name == "broken_link.py":
                raise OSError("broken symlink")
            return original_resolve(self_path, **kwargs)
        with patch.object(Path, "resolve", failing_resolve):
            results = discovery.walk(repo, ignore)
        assert any("real.py" in str(p) for p in results)
        assert not any("broken_link" in str(p) for p in results)


class TestIgnoreCoverage:
    """Targeted tests for uncovered ignore.py branches."""

    def test_path_outside_repo_not_ignored(self, tmp_path):
        """_evaluate returns False for paths outside repo root — lines 66-67."""
        from surfaces.cli.runtime.scanner.ignore import IgnoreResolver
        repo = tmp_path / "repo"; repo.mkdir()
        (repo / ".gitignore").write_text("*.log")
        r = IgnoreResolver(repo)
        outside = tmp_path / "outside.log"
        outside.write_text("x")
        # should_ignore with a path outside repo should not raise and return False
        assert not r.should_ignore(outside)

    def test_negation_marks_file_not_ignored(self, tmp_path):
        """Negation pattern causes result=True then False — line 87."""
        from surfaces.cli.runtime.scanner.ignore import IgnoreResolver
        repo = tmp_path / "repo"; repo.mkdir()
        (repo / ".gitignore").write_text("*.log\n!keep.log")
        keep = repo / "keep.log"; keep.write_text("x")
        drop = repo / "drop.log"; drop.write_text("x")
        r = IgnoreResolver(repo)
        assert not r.should_ignore(keep)
        assert r.should_ignore(drop)

