"""Tests added for the S-A harvest of eldrion-cli -> praxis-cli.

- Honesty gate (kernel invariant 3, mirrored from the praxis repo): no
  fabricated-benchmark artifact ever entered the copy.
- The rebrand is complete: no residual "eldrion" identifier survives.
- `connect` supports Antigravity alongside Claude Code (both stdio MCP).
"""
import re
from pathlib import Path

from surfaces.cli.services.connect_service import ConnectService

PKG_ROOT = Path(__file__).resolve().parents[1]  # surfaces/cli

# Banned tokens assembled from fragments so this test file never matches itself.
_BANNED = re.compile(
    "|".join([
        "super" + "iority",
        "comparative" + "_runner",
        "benchmark" + "_methodology",
        r"jitter\s*\(",
    ]),
    re.IGNORECASE,
)


def _source_files():
    for path in PKG_ROOT.rglob("*"):
        if path.suffix in {".py", ".md", ".toml", ".json"} and "__pycache__" not in path.parts:
            if path.name == Path(__file__).name:
                continue
            yield path


def test_no_fabricated_benchmark_artifacts_in_copy():
    """The 4 radioactive files never came across; no superiority/jitter reference exists."""
    hits = []
    for f in _source_files():
        text = f.read_text(encoding="utf-8", errors="ignore")
        for m in _BANNED.finditer(text):
            hits.append(f"{f.relative_to(PKG_ROOT)}: {m.group(0)!r}")
    assert not hits, "fabricated-benchmark contamination:\n" + "\n".join(hits)


def test_rebrand_complete_no_residual_eldrion():
    """User-facing rebrand is total: no 'eldrion' identifier survives in the package."""
    hits = []
    for f in _source_files():
        # eldrion.in is the deliberate distribution host (the pip index the updater
        # checks); allow the domain, still catch any other residual eldrion branding.
        text = f.read_text(encoding="utf-8", errors="ignore").lower().replace("eldrion.in", "")
        if "eldrion" in text:
            hits.append(str(f.relative_to(PKG_ROOT)))
    assert not hits, "residual 'eldrion' in: " + ", ".join(hits)


def test_wire_and_format_constants_preserved():
    """Compatibility contracts must remain byte-identical to the praxis brain.

    Asserted against the value the client actually serves rather than the text of
    a file: since S-P1 the server lives in the shared core, and a grep for a
    literal in a path that no longer exists guards nothing.
    """
    from praxis.brain.mcp_server import PROTOCOL_VERSION
    from praxis.contracts.brain_manifest_contract import (
        BRAIN_FORMAT_VERSION,
        BRAIN_SCHEMA_VERSION,
    )

    assert PROTOCOL_VERSION == "2024-11-05"
    assert (BRAIN_FORMAT_VERSION, BRAIN_SCHEMA_VERSION) == ("2.0.0-alpha", "1")


def test_skill_read_meter_records_executions(tmp_path):
    """Reading a certified skill appends a timestamped event (executions/week meter, G6a)."""
    from praxis.brain.artifact import write_artifact, load_artifact
    from praxis.brain.mcp_server import BrainMCPServer

    brain_dir = tmp_path / "brain"
    write_artifact(
        brain_dir, workspace_id="w", workspace_name="w", repositories=[],
        entities=[], claims=[], relationships=[], skills={"rule.md": "# Rule\nAlways X.\n"},
    )
    server = BrainMCPServer(load_artifact(brain_dir, verify=True))

    meter = brain_dir.parent / "skill_reads.jsonl"
    assert not meter.exists()
    server.call_tool("skills", {"name": "rule.md"})          # a read = an execution
    server.call_tool("skills", {})                           # listing is NOT an execution
    server.call_tool("skills", {"name": "rule.md"})
    lines = meter.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2, "one metered event per skill read, listing excluded"
    import json
    assert json.loads(lines[0])["skill"] == "rule.md" and json.loads(lines[0])["at"]


def test_connect_supports_claude_and_antigravity():
    ids = {t.id for t in ConnectService().targets()}
    assert {"claude", "antigravity"} <= ids


def test_connect_writes_antigravity_entry(tmp_path):
    (tmp_path / ".gemini").mkdir()  # simulate Antigravity installed
    svc = ConnectService(home=tmp_path)
    result = svc.connect("antigravity")
    assert result.action == "configured"
    import json
    cfg = tmp_path / ".gemini" / "config" / "mcp_config.json"
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["mcpServers"]["praxis-company-brain"] == {"command": "praxis", "args": ["mcp"]}
    # idempotent
    assert svc.connect("antigravity").action == "unchanged"
