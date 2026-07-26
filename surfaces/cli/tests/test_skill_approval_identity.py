"""S-R4 — certified skills record who approved them (ADR-0009).

`approve` used to copy bytes with no approver, no timestamp — the accountability
half of the moat (ADR-0002, invariant #2) existed only in prose. These pin that
approval stamps a real identity into the certified skill's frontmatter, refuses to
certify anonymously, surfaces the approver in `skills list`, and that the stamp
survives the ADR-0003 hash seal.
"""
from __future__ import annotations

import datetime
from pathlib import Path

from typer.testing import CliRunner

from surfaces.cli.app import app, container
from surfaces.cli.commands.skills import approve_skill, collect_certified
from surfaces.cli.contracts.identity_contract import UserIdentity

runner = CliRunner()

_CERTIFIABLE = (
    "---\n"
    "name: commit-style\n"
    "description: test\n"
    "---\n\n"
    "# Commit style\n\n"
    "Team conventions certified from discussion.\n\n"
    "## Requirements\n\n"
    "- Commits must use the conventional format\n"
    "  — [evidence](https://example.com/CONTRIBUTING.md#L1-L2)\n"
)


def _draft(store: Path, name: str = "commit-style.md") -> None:
    d = store / "drafts"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(_CERTIFIABLE, encoding="utf-8")


def _identity() -> UserIdentity:
    return UserIdentity(name="Ada Lovelace", email="ada@example.com", device_id="dev-1234abcd")


def test_approve_stamps_identity_into_frontmatter(tmp_path):
    store = tmp_path / "skills"
    _draft(store)
    target = approve_skill("commit-style", store, _identity())
    md = target.read_text(encoding="utf-8")
    assert "approved_by: Ada Lovelace <ada@example.com>" in md
    assert "device_id: dev-1234abcd" in md
    # approved_at is a real ISO-8601 timestamp, not a placeholder.
    line = next(x for x in md.splitlines() if x.startswith("approved_at:"))
    stamp = line.split("approved_at:", 1)[1].strip()
    datetime.datetime.fromisoformat(stamp)  # raises if not ISO
    # the stamp lives inside the frontmatter block, above the closing ---
    assert md.index("approved_by:") < md.index("\n---\n", md.index("---") + 3)


def test_approve_without_identity_is_refused(tmp_path):
    store = tmp_path / "skills"
    _draft(store)
    try:
        approve_skill("commit-style", store, None)
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("anonymous approval must be refused")
    # nothing was certified
    assert not (store / "certified").exists() or not list((store / "certified").glob("*.md"))


def _isolate_identity(tmp_path, monkeypatch):
    """Point the (import-time) container's identity dir at a scratch dir so the CLI
    never reads the developer's real ~/.praxis profile. skills_store() is now
    home-based, so PRAXIS_SKILLS_DIR isolates the draft/certified store."""
    workspace = tmp_path / ".praxis" / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(container.context, "workspace_dir", workspace)
    monkeypatch.setenv("PRAXIS_SKILLS_DIR", str(tmp_path / ".praxis" / "skills"))
    monkeypatch.chdir(tmp_path)
    return workspace


def test_cli_approve_without_profile_fails_loudly(tmp_path, monkeypatch):
    _isolate_identity(tmp_path, monkeypatch)
    _draft(tmp_path / ".praxis" / "skills")
    result = runner.invoke(app, ["skills", "approve", "commit-style"])
    assert result.exit_code != 0, result.output
    assert "login" in result.output.lower()
    assert not list((tmp_path / ".praxis" / "skills" / "certified").glob("*.md"))


def test_cli_approve_stamps_and_list_shows_approver(tmp_path, monkeypatch):
    workspace = _isolate_identity(tmp_path, monkeypatch)
    from surfaces.cli.services.identity_service import IdentityService
    IdentityService(workspace).create(name="Grace Hopper", email="grace@example.com")
    _draft(tmp_path / ".praxis" / "skills")

    approved = runner.invoke(app, ["skills", "approve", "commit-style"])
    assert approved.exit_code == 0, approved.output

    listed = runner.invoke(app, ["skills", "list"])
    assert listed.exit_code == 0, listed.output
    assert "Grace Hopper" in listed.output


def test_sealed_brain_carries_approver(tmp_path):
    store = tmp_path / "skills"
    _draft(store)
    approve_skill("commit-style", store, _identity())
    certified = collect_certified(store)
    assert certified and "approved_by: Ada Lovelace" in next(iter(certified.values()))

    from surfaces.cli.runtime.brain.artifact import write_artifact, load_artifact
    brain_dir = tmp_path / "brain"
    write_artifact(
        brain_dir,
        workspace_id="ws", workspace_name="ws",
        repositories=[], entities=[], claims=[], relationships=[],
        skills=certified,
    )
    load_artifact(brain_dir, verify=True)  # raises if the stamped bytes broke the seal
    served = (brain_dir / "skills" / "commit-style.md").read_text(encoding="utf-8")
    assert "approved_by: Ada Lovelace <ada@example.com>" in served
