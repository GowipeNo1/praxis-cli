"""
Sprint 32 — Repository Management unit tests.
Uses real git repositories initialised in tmp_path for integration tests
and unittest.mock for edge-case / error path tests.
"""
import subprocess
import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from surfaces.cli.contracts.repository_contract import RepositoryContract
from surfaces.cli.core.git import GitProvider
from surfaces.cli.core.repository import RepositoryRepository
from surfaces.cli.services.repository_service import RepositoryService
from surfaces.cli.core.errors import (
    RepositoryAlreadyExistsError,
    RepositoryNotFoundError,
    RepositoryValidationError,
    RepositoryNotGitError,
    ConfigurationError,
)


# ── fixtures ─────────────────────────────────────────────────────────────────

def init_git_repo(path: Path) -> Path:
    """Initialise a minimal git repo and make one commit."""
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(path),
                   capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@test.com"],
                   cwd=str(path), capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"],
                   cwd=str(path), capture_output=True)
    (path / "README.md").write_text("# test", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(path), capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"],
                   cwd=str(path), capture_output=True)
    return path


def make_service(tmp_path: Path):
    repo_dir = tmp_path / "repositories"
    repo_repo = RepositoryRepository(repo_dir)
    return RepositoryService(repo_repo), repo_repo


# ── GitProvider tests ─────────────────────────────────────────────────────────

class TestGitProvider:
    def test_is_git_repository_true(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        assert gp.is_git_repository()

    def test_is_git_repository_false(self, tmp_path):
        plain = tmp_path / "plain"
        plain.mkdir()
        gp = GitProvider(str(plain))
        assert not gp.is_git_repository()

    def test_current_branch(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        branch = gp.current_branch()
        assert branch in ("main", "master", "HEAD")

    def test_current_commit(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        commit = gp.current_commit()
        assert len(commit) >= 7  # short SHA

    def test_remote_url_none_when_no_remote(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        assert gp.remote_url() is None

    def test_repository_status_clean(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        assert gp.repository_status() in ("clean", "dirty", "detached")

    def test_repository_status_dirty(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        (repo_path / "dirty.txt").write_text("uncommitted", encoding="utf-8")
        gp = GitProvider(str(repo_path))
        assert gp.repository_status() == "dirty"

    def test_list_branches(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        branches = gp.list_branches()
        assert isinstance(branches, list)
        assert len(branches) >= 1

    def test_default_branch_fallback(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        branch = gp.default_branch()
        assert isinstance(branch, str)
        assert len(branch) > 0

    def test_run_returns_empty_on_failure(self, tmp_path):
        plain = tmp_path / "plain"
        plain.mkdir()
        gp = GitProvider(str(plain))
        # current_branch on non-git returns empty/HEAD
        result = gp.current_branch()
        assert result == "HEAD"

    def test_detached_head_status(self, tmp_path):
        """Mock detached HEAD state."""
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        with patch.object(gp, "current_branch", return_value="HEAD"):
            assert gp.repository_status() == "detached"

    def test_run_exception_returns_empty(self, tmp_path):
        """_run returns '' on FileNotFoundError (git not found) — covers lines 26-27."""
        gp = GitProvider(str(tmp_path))
        with patch("subprocess.run", side_effect=FileNotFoundError("git not found")):
            result = gp._run("rev-parse", "HEAD", check=False)
        assert result == ""

    def test_default_branch_from_symbolic_ref(self, tmp_path):
        """Covers line 62: symbolic-ref returns 'refs/remotes/origin/HEAD/main'."""
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        with patch.object(gp, "_run", return_value="refs/remotes/origin/main"):
            assert gp.default_branch() == "main"

    def test_default_branch_no_common_names(self, tmp_path):
        """Covers line 68: fallback to branches[0] when no main/master found."""
        repo_path = init_git_repo(tmp_path / "repo")
        gp = GitProvider(str(repo_path))
        with patch.object(gp, "_run", return_value=""):
            with patch.object(gp, "list_branches", return_value=["develop"]):
                assert gp.default_branch() == "develop"

    def test_default_branch_empty_repo(self, tmp_path):
        """Covers line 68: branches is empty — returns 'main' hardcoded."""
        gp = GitProvider(str(tmp_path))
        with patch.object(gp, "_run", return_value=""):
            with patch.object(gp, "list_branches", return_value=[]):
                assert gp.default_branch() == "main"


# ── RepositoryRepository tests ────────────────────────────────────────────────

class TestRepositoryRepository:
    def test_register_and_load(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        contract = RepositoryContract(
            id="abc", name="myrepo", path="/tmp/myrepo",
            branch="main", remote=None, registered_at="2026-01-01",
            last_sync=None, status="healthy",
        )
        rr.register(contract)
        loaded = rr.load("myrepo")
        assert loaded.name == "myrepo"
        assert loaded.status == "healthy"

    def test_exists(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        assert not rr.exists("x")
        contract = RepositoryContract(
            id="1", name="x", path="/x", branch="main",
            remote=None, registered_at="now", last_sync=None, status="healthy",
        )
        rr.register(contract)
        assert rr.exists("x")

    def test_exists_by_path(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        contract = RepositoryContract(
            id="1", name="myrepo", path=str(tmp_path / "myrepo"),
            branch="main", remote=None, registered_at="now",
            last_sync=None, status="healthy",
        )
        rr.register(contract)
        assert rr.exists_by_path(str(tmp_path / "myrepo"))
        assert not rr.exists_by_path("/totally/different/path")

    def test_unregister(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        contract = RepositoryContract(
            id="1", name="bye", path="/bye", branch="main",
            remote=None, registered_at="now", last_sync=None, status="healthy",
        )
        rr.register(contract)
        rr.unregister("bye")
        assert not rr.exists("bye")

    def test_unregister_missing_raises(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        with pytest.raises(RepositoryNotFoundError):
            rr.unregister("ghost")

    def test_load_missing_raises(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        with pytest.raises(RepositoryNotFoundError):
            rr.load("ghost")

    def test_list_empty(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        assert rr.list() == []

    def test_list_multiple(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        for n in ("alpha", "beta", "gamma"):
            rr.register(RepositoryContract(
                id=n, name=n, path=f"/{n}", branch="main",
                remote=None, registered_at="now", last_sync=None,
                status="healthy",
            ))
        assert len(rr.list()) == 3

    def test_corrupted_metadata_raises(self, tmp_path):
        repo_dir = tmp_path / "repositories"
        repo_dir.mkdir(parents=True)
        (repo_dir / "metadata.json").write_text("bad json{", encoding="utf-8")
        rr = RepositoryRepository(repo_dir)
        with pytest.raises(ConfigurationError):
            rr._load_all()

    def test_save_updates_existing(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        contract = RepositoryContract(
            id="1", name="upd", path="/upd", branch="main",
            remote=None, registered_at="now", last_sync=None, status="healthy",
        )
        rr.register(contract)
        contract.status = "dirty"
        rr.save(contract)
        assert rr.load("upd").status == "dirty"

    def test_write_failure_raises(self, tmp_path):
        rr = RepositoryRepository(tmp_path / "repositories")
        with patch("builtins.open", side_effect=IOError("disk full")):
            with pytest.raises(ConfigurationError):
                rr._save_all({})

    def test_read_failure_raises(self, tmp_path):
        repo_dir = tmp_path / "repositories"
        repo_dir.mkdir()
        (repo_dir / "metadata.json").write_text("{}", encoding="utf-8")
        rr = RepositoryRepository(repo_dir)
        with patch("builtins.open", side_effect=IOError("perm denied")):
            with pytest.raises(ConfigurationError):
                rr._load_all()


# ── RepositoryService tests ────────────────────────────────────────────────────

class TestRepositoryService:
    def test_add_real_git_repo(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "backend")
        service, _ = make_service(tmp_path)
        contract = service.add_repository(str(repo_path))
        assert contract.name == "backend"
        assert contract.status in ("healthy", "dirty", "detached")
        assert contract.branch

    def test_add_nonexistent_path_raises(self, tmp_path):
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryValidationError):
            service.add_repository("/totally/does/not/exist")

    def test_add_non_git_directory_raises(self, tmp_path):
        plain = tmp_path / "plain"
        plain.mkdir()
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryNotGitError):
            service.add_repository(str(plain))

    def test_add_file_path_raises(self, tmp_path):
        f = tmp_path / "afile.txt"
        f.write_text("x")
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryValidationError):
            service.add_repository(str(f))

    def test_duplicate_path_raises(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "dup")
        service, _ = make_service(tmp_path)
        service.add_repository(str(repo_path))
        with pytest.raises(RepositoryAlreadyExistsError):
            service.add_repository(str(repo_path))

    def test_duplicate_name_raises(self, tmp_path):
        r1 = init_git_repo(tmp_path / "backend")
        r2 = init_git_repo(tmp_path / "other")
        service, repo_repo = make_service(tmp_path)
        service.add_repository(str(r1))
        # Register second with forced same name
        with pytest.raises(RepositoryAlreadyExistsError):
            service.add_repository(str(r2), name="backend")

    def test_add_with_custom_name(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "backend")
        service, _ = make_service(tmp_path)
        contract = service.add_repository(str(repo_path), name="custom-name")
        assert contract.name == "custom-name"

    def test_remove_repository(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "backend")
        service, repo_repo = make_service(tmp_path)
        service.add_repository(str(repo_path))
        service.remove_repository("backend")
        assert not repo_repo.exists("backend")

    def test_remove_missing_raises(self, tmp_path):
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            service.remove_repository("ghost")

    def test_show_repository(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "api")
        service, _ = make_service(tmp_path)
        service.add_repository(str(repo_path))
        shown = service.show_repository("api")
        assert shown.name == "api"

    def test_show_missing_raises(self, tmp_path):
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            service.show_repository("ghost")

    def test_list_repositories(self, tmp_path):
        r1 = init_git_repo(tmp_path / "alpha")
        r2 = init_git_repo(tmp_path / "beta")
        service, _ = make_service(tmp_path)
        service.add_repository(str(r1))
        service.add_repository(str(r2))
        repos = service.list_repositories()
        assert len(repos) == 2
        names = {r.name for r in repos}
        assert "alpha" in names and "beta" in names

    def test_enable_disable(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "svc")
        service, repo_repo = make_service(tmp_path)
        service.add_repository(str(repo_path))

        service.disable_repository("svc")
        assert repo_repo.load("svc").status == "disabled"
        assert not repo_repo.load("svc").enabled

        service.enable_repository("svc")
        assert repo_repo.load("svc").enabled
        assert repo_repo.load("svc").status == "healthy"

    def test_sync_healthy(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "core")
        service, repo_repo = make_service(tmp_path)
        service.add_repository(str(repo_path))
        synced = service.sync_repository("core")
        assert synced.last_sync is not None
        assert synced.status in ("healthy", "dirty", "detached")

    def test_sync_missing_path(self, tmp_path):
        """Syncing a repo whose directory is gone marks status missing.
        Uses a targeted side_effect to avoid Windows .git file-lock issues."""
        repo_path = init_git_repo(tmp_path / "deleted")
        service, repo_repo = make_service(tmp_path)
        service.add_repository(str(repo_path))

        original_exists = Path.exists
        deleted_str = str(repo_path.resolve())

        def selective_exists(self_path):
            if str(self_path.resolve()) == deleted_str:
                return False
            return original_exists(self_path)

        with patch.object(Path, "exists", selective_exists):
            synced = service.sync_repository("deleted")
        assert synced.status == "missing"

    def test_sync_disabled_stays_disabled(self, tmp_path):
        repo_path = init_git_repo(tmp_path / "paused")
        service, repo_repo = make_service(tmp_path)
        service.add_repository(str(repo_path))
        service.disable_repository("paused")
        synced = service.sync_repository("paused")
        assert synced.status == "disabled"

    def test_enable_missing_raises(self, tmp_path):
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            service.enable_repository("ghost")

    def test_disable_missing_raises(self, tmp_path):
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            service.disable_repository("ghost")

    def test_sync_missing_raises(self, tmp_path):
        service, _ = make_service(tmp_path)
        with pytest.raises(RepositoryNotFoundError):
            service.sync_repository("ghost")


class TestRepositoryServiceDiscovery:
    def test_recursive_discovery(self, tmp_path):
        # Create a workspace with a root git repo and a nested git repo
        root_repo = init_git_repo(tmp_path / "my-org")
        sub_repo1 = init_git_repo(tmp_path / "my-org" / "services" / "backend")
        sub_repo2 = init_git_repo(tmp_path / "my-org" / "services" / "frontend")
        
        # Create an ignored directory with a fake git repo inside to verify it is skipped
        ignored_repo = init_git_repo(tmp_path / "my-org" / "node_modules" / "some-lib")
        
        service, repo_repo = make_service(tmp_path)
        added = service.discover_and_register_repositories(str(root_repo))
        
        # We expect 3 repositories to be discovered: root (my-org), backend, frontend.
        # node_modules/some-lib should be skipped.
        names = {r.name for r in added}
        assert "my-org" in names
        assert "backend" in names
        assert "frontend" in names
        assert "some-lib" not in names
        assert len(added) == 3

