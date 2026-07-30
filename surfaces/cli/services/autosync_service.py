"""Auto-sync: a fail-open git pre-push hook that keeps the Company Brain in sync with
the repo on every `git push`. Installed by `praxis push`.

Stdlib-only by design (no `surfaces.cli.app` import) so importing it never touches the
command registry — the hook logic stays a pure, independently testable service.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

HOOK_MARKER = "# praxis-autosync"
# Presence of the timebox is what makes an installed hook "current" — see
# install_pre_push_hook.
_TIMEBOX_SENTINEL = "PRAXIS_AUTOSYNC_TIMEOUT"
# The sync is a convenience; the push is the user's actual intent. So the sync is
# *timeboxed*, not merely fail-open — an unbounded `praxis build` here held every
# push open with all output on /dev/null, which reads as a dead network rather
# than as a hook (praxis 2026-07-30). "Fail-open" must mean bounded in time, not
# just zero on exit.
_HOOK_BLOCK = (
    f"{HOOK_MARKER} — keep the Company Brain synced on every git push (installed by `praxis push`).\n"
    "# Fail-open AND timeboxed: this can never block or delay your push.\n"
    "# Disable by removing this block; retune with PRAXIS_AUTOSYNC_TIMEOUT (seconds).\n"
    'if _praxis_tmo=$(command -v timeout || command -v gtimeout); then\n'
    '  "$_praxis_tmo" "${PRAXIS_AUTOSYNC_TIMEOUT:-90}" sh -c \\\n'
    "    'PRAXIS_AUTOSYNC=1 praxis build >/dev/null 2>&1 && PRAXIS_AUTOSYNC=1 praxis push >/dev/null 2>&1' \\\n"
    "    || echo \"praxis: brain auto-sync skipped this push (run 'praxis push' manually)\" >&2\n"
    "else\n"
    # macOS ships no `timeout`. Skipping beats running something we cannot bound.
    "  echo \"praxis: brain auto-sync skipped — no 'timeout' available to bound it "
    "(brew install coreutils, or run 'praxis push' manually)\" >&2\n"
    "fi\n"
)
_HOOK_SCRIPT = "#!/bin/sh\n" + _HOOK_BLOCK + "exit 0\n"


def find_repo_root() -> Optional[Path]:
    """Nearest ancestor of cwd containing a .git dir, or None."""
    for p in [Path.cwd(), *Path.cwd().parents]:
        if (p / ".git").is_dir():
            return p
    return None


def _replace_stale_block(existing: str) -> str:
    """Swap an older praxis-autosync block for the current one, leaving anything
    the user wrote around it untouched. The block runs from its marker line to
    the last line that mentions `praxis`."""
    lines = existing.splitlines()
    start = next(i for i, ln in enumerate(lines) if HOOK_MARKER in ln)
    end = start
    for i in range(start, len(lines)):
        if "praxis" in lines[i]:
            end = i
    return "\n".join(lines[:start] + _HOOK_BLOCK.rstrip("\n").splitlines()
                     + lines[end + 1:]) + "\n"


def install_pre_push_hook(repo_root: Path) -> Optional[str]:
    """Idempotently install the fail-open pre-push hook. Returns a status string, or
    None if `repo_root` isn't a git repo. Preserves any existing pre-push hook.

    A hook installed before the timebox landed carries the marker but hangs, so
    the marker alone cannot mean "current" — every machine that ever ran
    `praxis push` would keep the hanging version forever. A stale block is
    upgraded in place.
    """
    if not (repo_root / ".git").is_dir():
        return None
    hooks_dir = repo_root / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook = hooks_dir / "pre-push"
    existing = hook.read_text(encoding="utf-8", errors="ignore") if hook.exists() else ""
    status = "enabled"
    if HOOK_MARKER in existing:
        if _TIMEBOX_SENTINEL in existing:
            return "already enabled"
        existing, status = _replace_stale_block(existing), "upgraded"
        hook.write_text(existing, encoding="utf-8")
    else:
        hook.write_text(_HOOK_SCRIPT if not existing
                        else existing.rstrip("\n") + "\n\n" + _HOOK_BLOCK, encoding="utf-8")
    try:
        hook.chmod(0o755)  # no-op on Windows; Git for Windows runs it via bundled sh
    except OSError:
        pass
    return status
