"""S-R10 — Online flow II: MCP serving into a real agent.

Gate: a real agent answers a question from a certified skill with a working
permalink; the skill-read counter increments and is READABLE; disconnect /
stale-brain / no-brain paths degrade with a clear message, not a traceback.

The live IDE-agent half is human-gated (needs a deployed endpoint + a real
client). Everything an agent-executed sprint CAN prove offline is here:
  1. the served answer carries a resolvable permalink through JSON-RPC framing;
  2. the executions counter is readable via `status` (increment already covered
     by test_praxis_harvest.py::test_skill_read_meter_records_executions);
  3. absent / corrupt / incompatible brains raise BrainError (a clear message),
     never an escaping traceback, and the `mcp` launch surfaces it cleanly.
"""
import json

import pytest
from typer.testing import CliRunner
from unittest.mock import patch

from surfaces.cli.app import app, container
from surfaces.cli.core.errors import BrainError
from praxis.brain.artifact import load_artifact, write_artifact
from praxis.brain.mcp_server import BrainMCPServer
from praxis.contracts.claim_contract import ClaimContract

runner = CliRunner()

PERMALINK = "https://github.com/acme/backend/blob/abc123/docs/handbook.md#L5"


def _brain_with_permalink(tmp_path):
    brain_dir = tmp_path / "brain"
    claims = [
        ClaimContract(
            id="cl1", subject="services", predicate="must_use", object="OAuth2",
            confidence=0.9, evidence="ev1",
            metadata={
                "human_readable": "Services must use OAuth2 for auth.",
                "evidence_url": PERMALINK,
                "source": "docs",
            },
        ),
        # Filler so "oauth2" is a *rare* term, not corpus-ubiquitous — otherwise
        # the S-R8 document-frequency filter correctly drops it (a 1-claim corpus
        # makes every matching term 100%-frequent).
        ClaimContract(id="cl2", subject="deploys", predicate="require", object="review",
                       confidence=0.8, evidence="ev2",
                       metadata={"human_readable": "Deploys require review."}),
        ClaimContract(id="cl3", subject="commits", predicate="need", object="signoff",
                       confidence=0.8, evidence="ev3",
                       metadata={"human_readable": "Commits need signoff."}),
    ]
    write_artifact(
        brain_dir, workspace_id="ws1", workspace_name="WS", repositories=[],
        entities=[], claims=claims, relationships=[],
        skills={"auth.md": f"# Auth rule\nServices must use OAuth2.\n↳ {PERMALINK}\n"},
    )
    return brain_dir


# ── Clause 1: served answer carries a working permalink ─────────────────────

class TestServedPermalink:
    def test_search_result_carries_permalink_through_jsonrpc(self, tmp_path):
        """A claim served over tools/call reaches the agent WITH its evidence
        permalink — an uncited citation is a broken citation."""
        brain = load_artifact(_brain_with_permalink(tmp_path))
        server = BrainMCPServer(brain)
        resp = server.handle_request({
            "jsonrpc": "2.0", "method": "tools/call", "id": 1,
            "params": {"name": "search", "arguments": {"query": "OAuth2"}},
        })
        text = resp["result"]["content"][0]["text"]
        assert PERMALINK in text

    def test_certified_skill_served_with_its_permalink(self, tmp_path):
        """Reading the certified skill returns its content, permalink intact."""
        brain = load_artifact(_brain_with_permalink(tmp_path))
        server = BrainMCPServer(brain)
        result = server.call_tool("skills", {"name": "auth.md"})
        assert PERMALINK in result["content"]


# ── Clause 2: the executions counter is readable ────────────────────────────

class TestExecutionsReadable:
    def _write_meter(self, tmp_path, recent: int, old: int):
        import datetime as dt
        brain_dir = tmp_path / "brain"
        brain_dir.mkdir()
        (brain_dir / "manifest.json").write_text("{}", encoding="utf-8")
        meter = tmp_path / "skill_reads.jsonl"
        now = dt.datetime.now()
        rows = []
        for _ in range(recent):
            rows.append({"skill": "auth.md", "at": now.isoformat(timespec="seconds")})
        for _ in range(old):
            rows.append({"skill": "auth.md",
                         "at": (now - dt.timedelta(days=30)).isoformat(timespec="seconds")})
        meter.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return brain_dir

    def test_status_json_reports_executions_total_and_week(self, tmp_path):
        brain_dir = self._write_meter(tmp_path, recent=3, old=2)
        with patch.object(container, "get_brain_dir", return_value=brain_dir), \
             patch.object(container, "get_active_workspace_name", return_value="prod"):
            result = runner.invoke(app, ["status", "--json"])
        assert result.exit_code == 0, result.output
        ex = json.loads(result.output)["executions"]
        assert ex["total"] == 5
        assert ex["last_7d"] == 3

    def test_status_human_prints_executions_line(self, tmp_path):
        brain_dir = self._write_meter(tmp_path, recent=4, old=0)
        with patch.object(container, "get_brain_dir", return_value=brain_dir), \
             patch.object(container, "get_active_workspace_name", return_value="prod"):
            result = runner.invoke(app, ["status"])
        assert result.exit_code == 0, result.output
        assert "Executions" in result.output
        assert "4" in result.output

    def test_status_no_meter_reports_zero_not_crash(self, tmp_path):
        brain_dir = tmp_path / "brain"
        brain_dir.mkdir()
        with patch.object(container, "get_brain_dir", return_value=brain_dir), \
             patch.object(container, "get_active_workspace_name", return_value="prod"):
            result = runner.invoke(app, ["status", "--json"])
        assert result.exit_code == 0, result.output
        assert json.loads(result.output)["executions"] == {
            "total": 0, "last_7d": 0, "by_actor": {}}  # by_actor added by S-M1


# ── Clause 3: degrade with a clear message, never a traceback ────────────────

class TestDegradesCleanly:
    def test_absent_brain_raises_brainerror(self, tmp_path):
        with pytest.raises(BrainError):
            load_artifact(tmp_path / "nope", verify=True)

    def test_corrupt_jsonl_raises_brainerror_not_traceback(self, tmp_path):
        """A garbage row in claims.jsonl must fail closed with a clear message
        BEFORE the hash check would — not escape as a raw JSONDecodeError."""
        brain_dir = _brain_with_permalink(tmp_path)
        claims_file = brain_dir / "claims" / "claims.jsonl"
        with claims_file.open("a", encoding="utf-8") as fh:
            fh.write("{not valid json at all\n")
        with pytest.raises(BrainError):
            load_artifact(brain_dir, verify=True)

    def test_incompatible_manifest_raises_brainerror(self, tmp_path):
        """A structurally-different (stale-format) manifest must be a BrainError,
        not an escaping AttributeError from from_dict."""
        brain_dir = tmp_path / "brain"
        brain_dir.mkdir()
        # `workspace` as a bare string is the shape an older/newer format could
        # carry; from_dict does `ws.get(...)` and would AttributeError on it.
        (brain_dir / "manifest.json").write_text(
            json.dumps({"workspace": "not-a-dict", "brainHash": "x"}), encoding="utf-8")
        with pytest.raises(BrainError):
            load_artifact(brain_dir, verify=True)

    def test_mcp_command_no_brain_exits_clean_no_traceback(self, tmp_path):
        """`praxis mcp` with no brain exits 1 with a clear message and no
        Python traceback dumped to the client's server log."""
        empty = tmp_path / "empty"
        empty.mkdir()
        with patch.object(container, "get_brain_dir", return_value=empty):
            result = runner.invoke(app, ["mcp"], input="")
        assert result.exit_code == 1
        assert "Traceback" not in result.output

    def test_mcp_disconnect_on_eof_after_answering(self, tmp_path):
        """Client disconnect (stdin EOF) ends the loop cleanly after the server
        has answered — no traceback, no hang."""
        brain_dir = _brain_with_permalink(tmp_path)
        init = json.dumps({"jsonrpc": "2.0", "method": "initialize", "id": 1})
        with patch.object(container, "get_brain_dir", return_value=brain_dir):
            result = runner.invoke(app, ["mcp"], input=init + "\n")
        assert result.exit_code == 0, result.output
        assert "Traceback" not in result.output
        # the one line before EOF was answered
        assert '"protocolVersion"' in result.output
