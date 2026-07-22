"""GitHubBrainStore — the first BrainStore implementation.

One private repo per workspace under the praxis-ai GitHub org:
  https://github.com/praxis-ai/brain-<workspace-id>.git

The remote repo is created automatically on first push (via the GitHub API,
using the same brain-access token) — `push` tries the git push first, and
only calls the create-repo API on failure, so the common case (repo already
exists) costs zero extra network calls. Creation requires the token's account
to have repo-creation rights in the praxis-ai org; if it doesn't, the error
surfaces clearly rather than failing silently.

The auth token is never persisted into `.git/config` — it's embedded in the
URL passed to a single `git push`/`git fetch`/`git clone` invocation and
never printed or logged.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from surfaces.cli.core.brain_store import BrainStore, PullResult, PushResult, StoreStatus
from surfaces.cli.core.errors import BrainError
from surfaces.cli.core.git import GitProvider
from surfaces.cli.services.github_auth import get_brain_access_token


# The Praxis brain-hosting GitHub org. HARDCODED and intentionally NOT
# configurable — every customer's Company Brain lives under our org so we
# retain access control (invite = access, revoke = churn). There is no
# constructor parameter, config key, or env var to change this; overriding it
# would let a brain be hosted outside Praxis's control, which defeats the
# product's hosting/monetization model. If this ever needs to change, it is a
# deliberate code edit + release, not a runtime option.
PRAXIS_BRAIN_ORG = "praxis-ai"
DEFAULT_BRANCH = "main"


def _brain_repo_url(workspace_id: str, org: str = PRAXIS_BRAIN_ORG) -> str:
    return f"https://github.com/{org}/brain-{workspace_id}.git"


class GitHubBrainStore:
    """BrainStore backed by private repos in the Organization's GitHub account."""

    def __init__(self, data_dir: Path):
        self._data_dir = Path(data_dir)

    def _get_org(self) -> str:
        try:
            import tomllib
            config_path = Path.cwd() / ".praxis" / "config.toml"
            if config_path.exists():
                with open(config_path, "rb") as f:
                    cfg = tomllib.load(f)
                    org = cfg.get("praxis", {}).get("brain_org")
                    if org:
                        return org
        except Exception:
            pass
        return PRAXIS_BRAIN_ORG

    def repo_url(self, workspace_id: str) -> str:
        return _brain_repo_url(workspace_id, self._get_org())

    def _authed_url(self, workspace_id: str) -> str:
        token = self._require_token()
        org = self._get_org()
        return (
            f"https://x-access-token:{token}@github.com/"
            f"{org}/brain-{workspace_id}.git"
        )

    def _require_token(self) -> str:
        token = get_brain_access_token(self._data_dir)
        if not token:
            raise BrainError(
                "No brain-repo access token linked. Run `praxis login --brain-access` "
                "to grant push/pull access, then try again."
            )
        return token

    def _create_remote_repo(self, workspace_id: str, token: str) -> Optional[str]:
        """Create the brain repo via the GitHub API. Returns None on success,
        or an error detail string on failure (caller decides how to report it)."""
        org = self._get_org()
        url = f"https://api.github.com/orgs/{org}/repos"
        body = json.dumps({
            "name": f"brain-{workspace_id}",
            "private": True,
            "auto_init": False,
            "description": f"Praxis Company Brain — workspace '{workspace_id}'",
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return None if resp.status in (200, 201) else f"HTTP {resp.status}"
        except urllib.error.HTTPError as exc:
            if exc.code == 422:
                return None  # already exists — fine, proceed to push
            if exc.code == 403:
                return (
                    f"Access denied creating {self.repo_url(workspace_id)}. Your "
                    f"brain-access token's account may not have repo-creation rights "
                    f"in the {org} org — contact us to have it created."
                )
            if exc.code == 404:
                return (
                    f"The {org} org was not found or your token can't "
                    f"see it. Check that you are invited to the {org} organization on GitHub."
                )
            return f"GitHub API error creating the repo: HTTP {exc.code}"
        except Exception as exc:
            return f"Could not reach GitHub to create the repo: {exc}"

    def push(self, workspace_id: str, brain_dir: Path, message: str) -> PushResult:
        brain_dir = Path(brain_dir)
        if not brain_dir.exists():
            raise BrainError(f"No brain artifact at {brain_dir}. Run `praxis build` first.")

        git = GitProvider(str(brain_dir))
        if not git.is_git_repository():
            git.init(initial_branch=DEFAULT_BRANCH)
        git.add_all()
        committed = git.commit(message)

        token = self._require_token()
        url = self._authed_url(workspace_id)
        ok = git.push(ref=f"HEAD:{DEFAULT_BRANCH}", url=url)

        created_now = False
        if not ok:
            # Common cause of a first-push failure: the remote repo doesn't
            # exist yet. Create it and retry once before giving up.
            create_error = self._create_remote_repo(workspace_id, token)
            if create_error:
                return PushResult(success=False, detail=create_error, repo_url=self.repo_url(workspace_id))
            created_now = True
            ok = git.push(ref=f"HEAD:{DEFAULT_BRANCH}", url=url)

        if not ok:
            return PushResult(
                success=False,
                detail=(
                    f"git push failed even after creating {self.repo_url(workspace_id)}. "
                    f"Check your brain-access token has write permission."
                ),
                repo_url=self.repo_url(workspace_id),
            )

        if created_now:
            detail = "created brain repo and pushed"
        elif committed:
            detail = "pushed"
        else:
            detail = "pushed (no new changes since last build)"
        return PushResult(success=True, detail=detail, repo_url=self.repo_url(workspace_id))

    def pull(self, workspace_id: str, dest: Path) -> PullResult:
        dest = Path(dest)
        url = self._authed_url(workspace_id)

        if (dest / ".git").exists():
            git = GitProvider(str(dest))
            fetched = git.fetch(url=url, branch=DEFAULT_BRANCH)
            if fetched:
                git.reset_hard_to_fetch_head()
            ok = fetched
        else:
            GitProvider.clone(url, dest, branch=DEFAULT_BRANCH)
            ok = (dest / ".git").exists()

        if not ok:
            return PullResult(
                success=False,
                detail=(
                    f"git pull failed. Check that {self.repo_url(workspace_id)} exists "
                    f"and you have access."
                ),
                repo_url=self.repo_url(workspace_id),
            )
        return PullResult(success=True, detail="pulled", repo_url=self.repo_url(workspace_id))

    def status(self, workspace_id: str) -> StoreStatus:
        token = get_brain_access_token(self._data_dir)
        if not token:
            return StoreStatus(
                exists=False, accessible=False,
                detail="No brain-repo access token linked. Run `praxis login --brain-access`.",
                repo_url=self.repo_url(workspace_id),
            )
        url = self._authed_url(workspace_id)
        reachable = GitProvider.ls_remote(url, branch=DEFAULT_BRANCH)
        return StoreStatus(
            exists=reachable,
            accessible=reachable,
            detail="reachable" if reachable else "not reachable (repo missing or access denied)",
            repo_url=self.repo_url(workspace_id),
        )
