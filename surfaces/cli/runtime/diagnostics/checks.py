"""DiagnosticResult and check runner for praxis doctor.

All checks are deterministic — no AI, no network, no side effects.
Each check returns a DiagnosticResult with a status, message, and optional fix hint.
"""
from __future__ import annotations
import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class CheckStatus(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"


@dataclass
class DiagnosticResult:
    name: str
    status: CheckStatus
    message: str
    fix: Optional[str] = None

    @property
    def passed(self) -> bool:
        return self.status in (CheckStatus.PASS, CheckStatus.WARN)

    @property
    def icon(self) -> str:
        return {"pass": "✓", "warn": "⚠", "fail": "✗"}[self.status.value]

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "fix": self.fix,
        }


# ── Individual checks ─────────────────────────────────────────────────────────

def check_workspace_initialized(context: Any) -> DiagnosticResult:
    """Is there a .praxis directory or config in the working directory?"""
    cwd = Path.cwd()
    candidates = [
        cwd / ".praxis" / "config.toml",
        cwd / ".praxis.toml",
        Path.home() / ".praxis" / "config.toml",
    ]
    for p in candidates:
        if p.exists():
            return DiagnosticResult(
                name="workspace_init",
                status=CheckStatus.PASS,
                message=f"Workspace config found at {p}",
            )
    return DiagnosticResult(
        name="workspace_init",
        status=CheckStatus.WARN,
        message="No .praxis config found in current directory or home",
        fix="Run `praxis init` to initialize a Company Brain for this project",
    )


def check_memory_store(context: Any) -> DiagnosticResult:
    """Is the memory store accessible?"""
    try:
        data_dir = getattr(context, "workspace_dir", None) or Path.home() / ".praxis"
        mem_path = Path(str(data_dir))
        if mem_path.exists():
            return DiagnosticResult(
                name="memory_store",
                status=CheckStatus.PASS,
                message=f"Memory store accessible at {mem_path}",
            )
        return DiagnosticResult(
            name="memory_store",
            status=CheckStatus.WARN,
            message="Memory store directory not yet created",
            fix="Run `praxis init` to create the data directory",
        )
    except Exception as exc:
        return DiagnosticResult(
            name="memory_store",
            status=CheckStatus.FAIL,
            message=f"Memory store error: {exc}",
            fix="Check file system permissions on the workspace directory",
        )


def check_connectors(context: Any) -> DiagnosticResult:
    """Which connectors are available?"""
    try:
        from surfaces.cli.runtime.connector.connector_registry import build_default_registry
        reg = build_default_registry()
        ids = reg.list_ids()
        live = []
        dry_only = []
        for cid in ids:
            key_map = {
                "claude": "ANTHROPIC_API_KEY",
                "openai": "OPENAI_API_KEY",
                "gemini": "GEMINI_API_KEY",
            }
            key = key_map.get(cid)
            if key and not os.environ.get(key):
                dry_only.append(cid)
            else:
                live.append(cid)

        if dry_only:
            return DiagnosticResult(
                name="connectors",
                status=CheckStatus.WARN,
                message=f"Available: {', '.join(live or ['local', 'mcp'])}. "
                        f"Dry-run only (no API key): {', '.join(dry_only)}",
                fix=f"Set API keys to enable live mode: "
                    f"{', '.join(key_map[c] for c in dry_only if c in key_map)}",
            )
        return DiagnosticResult(
            name="connectors",
            status=CheckStatus.PASS,
            message=f"Connectors available: {', '.join(ids)}",
        )
    except Exception as exc:
        return DiagnosticResult(
            name="connectors",
            status=CheckStatus.FAIL,
            message=f"Connector registry error: {exc}",
        )


def check_config(context: Any) -> DiagnosticResult:
    """Is the Praxis configuration valid?"""
    try:
        cfg_provider = getattr(context, "config_provider", None)
        if cfg_provider is None:
            return DiagnosticResult(
                name="config",
                status=CheckStatus.WARN,
                message="No config provider attached to context",
                fix="Run `praxis init` to create a config",
            )
        cfg = cfg_provider.load()
        if isinstance(cfg, dict) and cfg:
            return DiagnosticResult(
                name="config",
                status=CheckStatus.PASS,
                message=f"Config loaded ({len(cfg)} keys)",
            )
        return DiagnosticResult(
            name="config",
            status=CheckStatus.WARN,
            message="Config is empty or uses all defaults",
            fix="Run `praxis config set <key> <value>` to customize",
        )
    except Exception as exc:
        return DiagnosticResult(
            name="config",
            status=CheckStatus.FAIL,
            message=f"Config error: {exc}",
            fix="Run `praxis config init` to recreate config",
        )


def check_python_version(_context: Any) -> DiagnosticResult:
    """Is Python 3.10+ installed?"""
    import sys
    major, minor = sys.version_info[:2]
    if major >= 3 and minor >= 10:
        return DiagnosticResult(
            name="python_version",
            status=CheckStatus.PASS,
            message=f"Python {major}.{minor} (3.10+ required)",
        )
    return DiagnosticResult(
        name="python_version",
        status=CheckStatus.FAIL,
        message=f"Python {major}.{minor} found — 3.10+ required",
        fix="Upgrade Python to 3.10 or later",
    )


def check_mcp_server(_context: Any) -> DiagnosticResult:
    """Is `praxis mcp` resolvable? (This is what `praxis connect` launches.)"""
    try:
        import surfaces.cli.commands.mcp  # noqa: F401
        import surfaces.cli.runtime.brain.mcp_server  # noqa: F401
    except Exception as exc:
        return DiagnosticResult(
            name="mcp",
            status=CheckStatus.FAIL,
            message=f"`praxis mcp` failed to import: {exc}",
            fix="Reinstall Praxis (pip install -e .).",
        )
    return DiagnosticResult(
        name="mcp",
        status=CheckStatus.PASS,
        message="`praxis mcp` is resolvable",
    )


def check_ai_connectors(_context: Any) -> DiagnosticResult:
    """Is at least one AI tool connected via `praxis connect`?"""
    try:
        from surfaces.cli.services.connect_service import ConnectService
        status = ConnectService().status()
        connected = [s["display_name"] for s in status if s["configured"]]
        if connected:
            return DiagnosticResult(
                name="connect",
                status=CheckStatus.PASS,
                message=f"AI tools connected: {', '.join(connected)}",
            )
        detected = [s["display_name"] for s in status if s["detected"]]
        return DiagnosticResult(
            name="connect",
            status=CheckStatus.WARN,
            message=f"No AI tools connected yet. Detected: {detected or 'none'}",
            fix="Run `praxis connect` to wire your AI tools to the Company Brain",
        )
    except Exception as exc:
        return DiagnosticResult(
            name="connect",
            status=CheckStatus.FAIL,
            message=f"Connect status error: {exc}",
        )


# ── Registry ──────────────────────────────────────────────────────────────────

_ALL_CHECKS = {
    "init":       check_workspace_initialized,
    "memory":     check_memory_store,
    "connectors": check_connectors,
    "config":     check_config,
    "python":     check_python_version,
    "mcp":        check_mcp_server,
    "connect":    check_ai_connectors,
}


def run_checks(
    context: Any,
    check_names: Optional[List[str]] = None,
) -> List[DiagnosticResult]:
    """Run the requested checks (or all checks if check_names is None)."""
    names = check_names if check_names else list(_ALL_CHECKS.keys())
    results: List[DiagnosticResult] = []
    for name in names:
        fn = _ALL_CHECKS.get(name)
        if fn:
            try:
                results.append(fn(context))
            except Exception as exc:
                results.append(DiagnosticResult(
                    name=name,
                    status=CheckStatus.FAIL,
                    message=f"Check raised unexpected error: {exc}",
                ))
    return results


def run_autofix(context: Any, results: List[DiagnosticResult]) -> List[str]:
    """Perform automatic repairs on warnings/failures."""
    fixes_applied: List[str] = []

    for r in results:
        if r.passed and r.status != CheckStatus.WARN:
            continue

        if r.name == "workspace_init":
            config_dir = Path.cwd() / ".praxis"
            config_dir.mkdir(parents=True, exist_ok=True)
            cfg_file = config_dir / "config.toml"
            if not cfg_file.exists():
                cfg_file.write_text(
                    "[praxis]\nworkspace = \"default\"\ndefault_connector = \"local\"\nenable_routing = true\n",
                    encoding="utf-8"
                )
                fixes_applied.append(f"Initialized workspace config at {cfg_file}")

        elif r.name == "memory_store":
            data_dir = getattr(context, "workspace_dir", None) or Path.home() / ".praxis"
            Path(str(data_dir)).mkdir(parents=True, exist_ok=True)
            fixes_applied.append(f"Created memory store directory at {data_dir}")

        elif r.name == "connect":
            try:
                from surfaces.cli.services.connect_service import ConnectService
                svc = ConnectService()
                for t in svc.targets():
                    if t.detected and not t.configured:
                        res = svc.connect(t.id)
                        if res.action == "configured":
                            fixes_applied.append(f"Auto-connected {res.display_name} to Company Brain over MCP")
            except Exception:
                pass

    return fixes_applied





