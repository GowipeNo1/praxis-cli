"""Tests for GitProvider write ops and GitHubBrainStore (Sprint 49-B).

All git operations run against local bare repos on disk — no network calls
to github.com. GitHubBrainStore's URL-construction/token logic is exercised
by monkeypatching `_authed_url` to point at the local bare repo path.
"""
import pytest

from surfaces.cli.core.errors import BrainError
from surfaces.cli.core.git import GitProvider
from surfaces.cli.services.github_brain_store import GitHubBrainStore


def _make_bare_remote(tmp_path, name="remote.git"):
    remote_path = tmp_path / name
    GitProvider(str(remote_path)).path.mkdir(parents=True, exist_ok=True)
    import subprocess
    subprocess.run(["git", "init", "--bare", "-b", "main", str(remote_path)],
                    capture_output=True, text=True)
    return remote_path


class TestGitProviderWriteOps:
    def test_init_creates_repo(self, tmp_path):
        repo = tmp_path / "r1"
        git = GitProvider(str(repo))
        git.init()
        assert git.is_git_repository()

    def test_init_is_idempotent(self, tmp_path):
        repo = tmp_path / "r1"
        git = GitProvider(str(repo))
        git.init()
        git.init()  # should not raise
        assert git.is_git_repository()

    def test_commit_with_no_staged_changes_returns_false(self, tmp_path):
        repo = tmp_path / "r1"
        git = GitProvider(str(repo))
        git.init()
        assert git.commit("empty") is False

    def test_add_and_commit(self, tmp_path):
        repo = tmp_path / "r1"
        (repo).mkdir()
        (repo / "file.txt").write_text("hello", encoding="utf-8")
        git = GitProvider(str(repo))
        git.init()
        (repo / "file.txt").write_text("hello", encoding="utf-8")
        git.add_all()
        committed = git.commit("first commit")
        assert committed is True

    def test_push_and_clone_round_trip(self, tmp_path):
        remote = _make_bare_remote(tmp_path)

        local = tmp_path / "local"
        git = GitProvider(str(local))
        git.init()
        (local / "a.txt").write_text("content", encoding="utf-8")
        git.add_all()
        git.commit("initial")
        pushed = git.push(ref="HEAD:main", url=str(remote))
        assert pushed is True

        dest = tmp_path / "cloned"
        cloned = GitProvider.clone(str(remote), dest, branch="main")
        assert (dest / "a.txt").exists()
        assert (dest / "a.txt").read_text(encoding="utf-8") == "content"

    def test_fetch_and_reset_hard_updates_local(self, tmp_path):
        remote = _make_bare_remote(tmp_path)

        local1 = tmp_path / "local1"
        git1 = GitProvider(str(local1))
        git1.init()
        (local1 / "a.txt").write_text("v1", encoding="utf-8")
        git1.add_all()
        git1.commit("v1")
        git1.push(ref="HEAD:main", url=str(remote))

        local2 = GitProvider.clone(str(remote), tmp_path / "local2", branch="main")

        (local1 / "a.txt").write_text("v2", encoding="utf-8")
        git1.add_all()
        git1.commit("v2")
        git1.push(ref="HEAD:main", url=str(remote))

        fetched = local2.fetch(url=str(remote), branch="main")
        assert fetched is True
        local2.reset_hard_to_fetch_head()
        assert (local2.path / "a.txt").read_text(encoding="utf-8") == "v2"

    def test_ls_remote_true_for_existing_branch(self, tmp_path):
        remote = _make_bare_remote(tmp_path)
        local = tmp_path / "local"
        git = GitProvider(str(local))
        git.init()
        (local / "a.txt").write_text("x", encoding="utf-8")
        git.add_all()
        git.commit("c")
        git.push(ref="HEAD:main", url=str(remote))
        assert GitProvider.ls_remote(str(remote), branch="main") is True

    def test_ls_remote_false_for_missing_repo(self, tmp_path):
        missing = tmp_path / "does-not-exist.git"
        assert GitProvider.ls_remote(str(missing), branch="main") is False


def _write_brain(brain_dir):
    brain_dir.mkdir(parents=True, exist_ok=True)
    (brain_dir / "manifest.json").write_text('{"brainVersion": "x"}', encoding="utf-8")


@pytest.fixture
def store_with_local_remote(tmp_path, monkeypatch):
    """A GitHubBrainStore whose _authed_url points at a local bare repo."""
    remote = _make_bare_remote(tmp_path)
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    store = GitHubBrainStore(data_dir)
    monkeypatch.setattr(store, "_authed_url", lambda workspace_id: str(remote))
    monkeypatch.setattr(store, "_require_token", lambda: "fake-token")
    return store, remote


class TestGitHubBrainStore:
    def test_push_missing_artifact_raises(self, store_with_local_remote, tmp_path):
        store, _ = store_with_local_remote
        with pytest.raises(BrainError, match="No brain artifact"):
            store.push("ws1", tmp_path / "nowhere", "msg")

    def test_push_succeeds_and_creates_commit(self, store_with_local_remote, tmp_path):
        store, remote = store_with_local_remote
        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)

        result = store.push("ws1", brain_dir, "brain: build")
        assert result.success is True

    def test_push_twice_no_changes_still_succeeds(self, store_with_local_remote, tmp_path):
        store, remote = store_with_local_remote
        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        store.push("ws1", brain_dir, "first")
        result = store.push("ws1", brain_dir, "second")
        assert result.success is True
        assert "no new changes" in result.detail

    def test_pull_after_push_round_trips(self, store_with_local_remote, tmp_path):
        store, remote = store_with_local_remote
        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        store.push("ws1", brain_dir, "build")

        dest = tmp_path / "pulled"
        result = store.pull("ws1", dest)
        assert result.success is True
        assert (dest / "manifest.json").exists()

    def test_pull_second_time_updates_existing_clone(self, store_with_local_remote, tmp_path):
        store, remote = store_with_local_remote
        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        store.push("ws1", brain_dir, "v1")

        dest = tmp_path / "pulled"
        store.pull("ws1", dest)

        (brain_dir / "manifest.json").write_text('{"brainVersion": "y"}', encoding="utf-8")
        store.push("ws1", brain_dir, "v2")

        result = store.pull("ws1", dest)
        assert result.success is True
        assert '"y"' in (dest / "manifest.json").read_text(encoding="utf-8")

    def test_status_reachable_after_push(self, store_with_local_remote, tmp_path, monkeypatch):
        store, remote = store_with_local_remote
        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        store.push("ws1", brain_dir, "build")

        monkeypatch.setattr(
            "surfaces.cli.services.github_brain_store.get_brain_access_token",
            lambda data_dir: "fake-token",
        )
        status = store.status("ws1")
        assert status.accessible is True

    def test_no_token_raises_clear_error(self, tmp_path):
        store = GitHubBrainStore(tmp_path / "data")
        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        with pytest.raises(BrainError, match="No brain-repo access token"):
            store.push("ws1", brain_dir, "msg")

    def test_status_no_token(self, tmp_path):
        store = GitHubBrainStore(tmp_path / "data")
        status = store.status("ws1")
        assert status.accessible is False
        assert "No brain-repo access token" in status.detail

    def test_repo_url_convention(self, tmp_path):
        store = GitHubBrainStore(tmp_path / "data")
        assert store.repo_url("acme") == "https://github.com/praxis-ai/brain-acme.git"

    def test_org_is_hardcoded_and_not_overridable(self, tmp_path):
        # The org must not be settable via constructor — hosting must stay in
        # the praxis-ai org (access-control / monetization invariant).
        import inspect
        sig = inspect.signature(GitHubBrainStore.__init__)
        assert list(sig.parameters.keys()) == ["self", "data_dir"]
        from surfaces.cli.services.github_brain_store import PRAXIS_BRAIN_ORG
        assert PRAXIS_BRAIN_ORG == "praxis-ai"


class TestAutoRepoCreation:
    """push() must auto-create the remote repo on first push (no manual step)."""

    def test_push_creates_repo_when_missing_then_succeeds(self, tmp_path, monkeypatch):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        store = GitHubBrainStore(data_dir)
        monkeypatch.setattr(
            "surfaces.cli.services.github_brain_store.get_brain_access_token",
            lambda data_dir: "fake-token",
        )

        # No remote exists yet — _authed_url points at a bare repo that
        # doesn't exist until _create_remote_repo "creates" it (simulated).
        remote = tmp_path / "not-created-yet.git"
        monkeypatch.setattr(store, "_authed_url", lambda workspace_id: str(remote))

        created_calls = []

        def fake_create(workspace_id, token):
            created_calls.append(workspace_id)
            import subprocess
            subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)],
                            capture_output=True, text=True)
            return None  # success

        monkeypatch.setattr(store, "_create_remote_repo", fake_create)

        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        result = store.push("ws1", brain_dir, "first build")

        assert result.success is True
        assert created_calls == ["ws1"]
        assert "created brain repo" in result.detail

    def test_push_reports_creation_failure_clearly(self, tmp_path, monkeypatch):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        store = GitHubBrainStore(data_dir)
        monkeypatch.setattr(
            "surfaces.cli.services.github_brain_store.get_brain_access_token",
            lambda data_dir: "fake-token",
        )
        monkeypatch.setattr(store, "_authed_url", lambda workspace_id: str(tmp_path / "nope.git"))
        monkeypatch.setattr(
            store, "_create_remote_repo",
            lambda workspace_id, token: "Access denied creating the repo.",
        )

        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        result = store.push("ws1", brain_dir, "first build")

        assert result.success is False
        assert "Access denied" in result.detail

    def test_second_push_does_not_attempt_creation(self, store_with_local_remote, tmp_path, monkeypatch):
        """Once the repo exists, push succeeds on the first git push — no
        create-repo API call should happen (zero extra network cost)."""
        store, remote = store_with_local_remote
        brain_dir = tmp_path / "brain"
        _write_brain(brain_dir)
        store.push("ws1", brain_dir, "first")

        create_calls = []
        monkeypatch.setattr(
            store, "_create_remote_repo",
            lambda workspace_id, token: create_calls.append(workspace_id),
        )
        result = store.push("ws1", brain_dir, "second")
        assert result.success is True
        assert create_calls == []
