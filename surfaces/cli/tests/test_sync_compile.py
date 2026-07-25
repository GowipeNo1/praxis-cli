"""Regression: the workspace compile actually extracts entities.

`praxis sync` used to only scan and read a nonexistent `get_statistics()` → it never
compiled, so the brain was always empty. `compile_registered_repos` now drives the real
per-repo compilers; this pins that a registered repo with source yields entities/claims.
"""
from surfaces.cli.commands.skills import compile_registered_repos


class _Repo:
    def __init__(self, name, path):
        self.name, self.path, self.enabled = name, str(path), True


class _RepoService:
    def __init__(self, repos):
        self._repos = repos

    def list_repositories(self):
        return self._repos


def test_compile_registered_repos_extracts_code(tmp_path):
    (tmp_path / "store.py").write_text(
        "import os\n\nclass Store:\n    def get(self, k):\n        return k\n", encoding="utf-8")
    svc = _RepoService([_Repo("r", tmp_path)])
    entities, claims, relationships, repositories = compile_registered_repos(svc)
    # 4th element is RepositorySource[] so the manifest records "built from" (not []).
    assert [rs.id for rs in repositories] == ["r"]
    assert any(e.name == "Store" and e.kind == "Class" for e in entities), \
        f"expected a Store class entity, got {[e.name for e in entities]}"
    assert claims  # e.g. "store.py contains Store"


def test_skips_missing_and_disabled_repos(tmp_path):
    disabled = _Repo("off", tmp_path); disabled.enabled = False
    missing = _Repo("gone", tmp_path / "does_not_exist")
    entities, claims, relationships, repositories = compile_registered_repos(
        _RepoService([disabled, missing]))
    assert repositories == [] and entities == []
