"""
GitProvider isolates all subprocess/git interactions.
No other module may call subprocess.run for git commands.
"""
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


# Field/record separators used to parse `git log` unambiguously (paths/subjects
# can contain almost anything except these control chars).
_FIELD_SEP = "\x1f"   # between header fields within a commit
_RECORD_SEP = "\x1e"  # before each commit record


@dataclass
class Commit:
    """A single commit with the files it touched. Author email is deliberately
    omitted — name only, to keep PII out of the compiled brain."""
    sha: str
    author: str
    timestamp: int
    subject: str
    files: List[str] = field(default_factory=list)


class GitProvider:
    def __init__(self, path: str):
        self.path = Path(path).resolve()

    # ── internal ──────────────────────────────────────────────────────────
    def _run(self, *args: str, check: bool = True) -> str:
        """Run a git command and return stdout. Returns empty string on failure."""
        try:
            result = subprocess.run(
                ["git", *args],
                cwd=str(self.path),
                capture_output=True,
                encoding="utf-8",
                check=check,
            )
            return result.stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError, OSError):
            return ""

    # ── public API ────────────────────────────────────────────────────────
    def is_git_repository(self) -> bool:
        """Return True if path contains a .git directory or file."""
        return (self.path / ".git").exists()

    def current_branch(self) -> str:
        """Return the current branch name, or HEAD if detached."""
        branch = self._run("rev-parse", "--abbrev-ref", "HEAD", check=False)
        return branch if branch else "HEAD"

    def current_commit(self) -> str:
        """Return the short SHA of the current commit, or empty string."""
        return self._run("rev-parse", "--short", "HEAD", check=False)

    def remote_url(self) -> Optional[str]:
        """Return the origin remote URL, or None if no remote."""
        url = self._run("remote", "get-url", "origin", check=False)
        return url if url else None

    def repository_status(self) -> str:
        """Return 'clean', 'dirty', or 'detached'."""
        branch = self.current_branch()
        if branch == "HEAD":
            return "detached"
        status = self._run("status", "--porcelain", check=False)
        return "dirty" if status else "clean"

    def default_branch(self) -> str:
        """Attempt to determine the default remote branch (main/master)."""
        result = self._run(
            "symbolic-ref", "refs/remotes/origin/HEAD", check=False
        )
        if result:
            return result.split("/")[-1]
        # Fallback: check common names
        branches = self.list_branches()
        for candidate in ("main", "master"):
            if candidate in branches:
                return candidate
        return branches[0] if branches else "main"

    def list_branches(self) -> List[str]:
        """Return list of local branch names."""
        raw = self._run("branch", "--format=%(refname:short)", check=False)
        return [b.strip() for b in raw.splitlines() if b.strip()]

    # ── write operations (brain artifact hosting) ───────────────────────────
    # These mutate the local working tree / talk to a remote. Tokens are never
    # persisted into `.git/config` — callers pass an authenticated URL as an
    # explicit push/clone/fetch target, used once and not written to disk.

    def init(self, initial_branch: str = "main") -> None:
        """Initialize a new repository at self.path (creates the dir if needed)."""
        self.path.mkdir(parents=True, exist_ok=True)
        if (self.path / ".git").exists():
            return
        result = self._run("init", "-b", initial_branch, check=False)
        if not (self.path / ".git").exists():
            # Older git without `-b` support — init then rename the branch.
            self._run("init", check=False)
            self._run("checkout", "-b", initial_branch, check=False)

    def add_all(self) -> None:
        self._run("add", "-A", check=False)

    def has_staged_changes(self) -> bool:
        # `git diff --cached --quiet` exits 1 when there IS a diff.
        result = subprocess.run(
            ["git", "diff", "--cached", "--quiet"],
            cwd=str(self.path), capture_output=True, encoding="utf-8",
        )
        return result.returncode != 0

    def commit(self, message: str, author: Optional[str] = None) -> bool:
        """Commit staged changes. Returns False if there was nothing to commit."""
        if not self.has_staged_changes():
            return False
        args = ["commit", "-m", message]
        if author:
            args += ["--author", author]
        self._run(*args, check=False)
        return True

    def set_remote(self, url: str, name: str = "origin") -> None:
        existing = self._run("remote", "get-url", name, check=False)
        if existing:
            self._run("remote", "set-url", name, url, check=False)
        else:
            self._run("remote", "add", name, url, check=False)

    def push(self, ref: str = "HEAD:main", url: Optional[str] = None, remote: str = "origin") -> bool:
        """Push to `url` if given (not persisted), else the named remote."""
        target = url if url else remote
        result = subprocess.run(
            ["git", "push", target, ref],
            cwd=str(self.path), capture_output=True, encoding="utf-8",
        )
        return result.returncode == 0

    def fetch(self, url: Optional[str] = None, remote: str = "origin", branch: str = "main") -> bool:
        target = url if url else remote
        result = subprocess.run(
            ["git", "fetch", target, branch],
            cwd=str(self.path), capture_output=True, encoding="utf-8",
        )
        return result.returncode == 0

    def reset_hard_to_fetch_head(self) -> None:
        self._run("reset", "--hard", "FETCH_HEAD", check=False)

    @staticmethod
    def ls_remote(url: str, branch: str = "main") -> bool:
        """Cheap reachability/permission probe — True if `branch` exists at `url`."""
        result = subprocess.run(
            ["git", "ls-remote", "--exit-code", url, branch],
            capture_output=True, encoding="utf-8",
        )
        return result.returncode == 0

    @staticmethod
    def clone(url: str, dest: Path, branch: str = "main") -> "GitProvider":
        """Clone `url` into `dest` (which must not exist) and return a GitProvider for it."""
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "clone", "--branch", branch, "--single-branch", url, str(dest)],
            cwd=str(dest.parent), capture_output=True, encoding="utf-8",
        )
        return GitProvider(str(dest))

    def commit_history(self, max_count: int = 2000) -> List[Commit]:
        """Return commits (newest first) with the files each touched.

        Single git call; churn/co-change/ownership are computed in Python from
        this. Merges are excluded so co-change signal reflects real edits.
        """
        pretty = (
            f"{_RECORD_SEP}%H{_FIELD_SEP}%an{_FIELD_SEP}%at{_FIELD_SEP}%s"
        )
        raw = self._run(
            "log",
            "--no-merges",
            f"-n{max_count}",
            f"--pretty=format:{pretty}",
            "--name-only",
            check=False,
        )
        if not raw:
            return []

        commits: List[Commit] = []
        for record in raw.split(_RECORD_SEP):
            record = record.strip("\n")
            if not record:
                continue
            lines = record.split("\n")
            header = lines[0].split(_FIELD_SEP)
            if len(header) != 4:
                continue
            sha, author, ts, subject = header
            try:
                timestamp = int(ts)
            except ValueError:
                timestamp = 0
            files = [ln.strip() for ln in lines[1:] if ln.strip()]
            commits.append(
                Commit(
                    sha=sha,
                    author=author,
                    timestamp=timestamp,
                    subject=subject,
                    files=files,
                )
            )
        return commits
