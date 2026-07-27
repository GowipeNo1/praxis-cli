"""Tests for BrainMCPServer — the stdio MCP tool surface over a brain artifact."""
import pytest

from praxis.brain.artifact import load_artifact, write_artifact
from praxis.brain.mcp_server import BrainMCPServer
from praxis.contracts.claim_contract import ClaimContract
from praxis.contracts.entity_contract import EntityContract
from praxis.contracts.relationship_contract import RelationshipContract


@pytest.fixture
def brain(tmp_path):
    brain_dir = tmp_path / "brain"
    entities = [
        EntityContract(id="e1", name="AuthService", kind="Class", repository="backend",
                        document="auth.py", chunk="c1", evidence_id="ev1", metadata={}),
        EntityContract(id="e2", name="UserModel", kind="Class", repository="backend",
                        document="user.py", chunk="c2", evidence_id="ev2", metadata={}),
    ]
    claims = [
        ClaimContract(id="cl1", subject="auth.py", predicate="is_change_hotspot",
                       object="6 commits", confidence=0.8, evidence="ev1",
                       metadata={"human_readable": "auth.py changed in 6 commits — a hotspot.", "source": "git-history"}),
        ClaimContract(id="cl2", subject="backend", predicate="defines", object="AuthService",
                       confidence=0.9, evidence="ev1", metadata={"human_readable": "backend defines AuthService."}),
    ]
    relationships = [
        RelationshipContract(id="r1", source="e1", target="e2", type="uses", evidence_id="ev1", metadata={}),
    ]
    write_artifact(
        brain_dir, workspace_id="ws1", workspace_name="WS", repositories=[],
        entities=entities, claims=claims, relationships=relationships,
        skills={"SKILLS.md": "# Skills\n- [Auth](auth.md)", "auth.md": "# Auth\nHow auth works."},
        decisions={},
    )
    return load_artifact(brain_dir)


class TestTools:
    def test_list_tools_exposes_the_shared_core_surface(self, brain):
        """Since S-P1 the client serves the shared core's server, so the four
        original tools are joined by the governance.* and session.* tools the
        kernel already served over the gateway. One core, one tool surface."""
        server = BrainMCPServer(brain)
        names = {t["name"] for t in server.list_tools()}
        assert {"search", "ask", "graph", "skills"} <= names
        assert {"governance.status", "session.create", "get_context"} <= names

    def test_search_finds_matching_claim(self, brain):
        server = BrainMCPServer(brain)
        result = server.call_tool("search", {"query": "hotspot"})
        assert len(result["results"]) == 1
        assert result["results"][0]["subject"] == "auth.py"

    def test_search_no_match_empty_results(self, brain):
        server = BrainMCPServer(brain)
        result = server.call_tool("search", {"query": "nonexistent-term-xyz"})
        assert result["results"] == []

    def test_ask_synthesizes_answer_with_evidence(self, brain):
        server = BrainMCPServer(brain)
        result = server.call_tool("ask", {"question": "auth hotspot"})
        assert "auth.py" in result["answer"]
        assert result["evidence"]

    def test_ask_no_match_says_so(self, brain):
        server = BrainMCPServer(brain)
        result = server.call_tool("ask", {"question": "zzz-nonexistent"})
        assert "no claims" in result["answer"].lower()
        assert result["evidence"] == []

    def test_graph_returns_entity_and_relationships(self, brain):
        server = BrainMCPServer(brain)
        result = server.call_tool("graph", {"entity": "AuthService"})
        assert len(result["entities"]) == 1
        assert result["entities"][0]["name"] == "AuthService"
        assert len(result["relationships"]) == 1

    def test_skills_lists_files(self, brain):
        server = BrainMCPServer(brain)
        result = server.call_tool("skills", {})
        assert "SKILLS.md" in result["files"]
        assert "auth.md" in result["files"]

    def test_skills_reads_named_file(self, brain):
        server = BrainMCPServer(brain)
        result = server.call_tool("skills", {"name": "auth.md"})
        assert "How auth works" in result["content"]

    def test_skills_rejects_path_traversal(self, brain):
        server = BrainMCPServer(brain)
        with pytest.raises(FileNotFoundError):
            server.call_tool("skills", {"name": "../../../etc/passwd"})

    def test_unknown_tool_raises(self, brain):
        server = BrainMCPServer(brain)
        with pytest.raises(KeyError):
            server.call_tool("nonexistent_tool", {})


class TestJsonRpcFraming:
    def test_initialize(self, brain):
        server = BrainMCPServer(brain)
        resp = server.handle_request({"jsonrpc": "2.0", "method": "initialize", "id": 1})
        assert resp["result"]["protocolVersion"] == "2024-11-05"
        assert resp["id"] == 1

    def test_notification_returns_none(self, brain):
        server = BrainMCPServer(brain)
        resp = server.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"})
        assert resp is None

    def test_tools_list(self, brain):
        server = BrainMCPServer(brain)
        resp = server.handle_request({"jsonrpc": "2.0", "method": "tools/list", "id": 2})
        names = {t["name"] for t in resp["result"]["tools"]}
        assert {"search", "ask", "graph", "skills"} <= names
        assert all(t.get("inputSchema") for t in resp["result"]["tools"])

    def test_tools_call_wraps_result_as_text_content(self, brain):
        server = BrainMCPServer(brain)
        resp = server.handle_request({
            "jsonrpc": "2.0", "method": "tools/call", "id": 3,
            "params": {"name": "search", "arguments": {"query": "hotspot"}},
        })
        assert resp["result"]["content"][0]["type"] == "text"
        import json
        payload = json.loads(resp["result"]["content"][0]["text"])
        assert payload["results"]

    def test_tools_call_error_becomes_jsonrpc_error(self, brain):
        server = BrainMCPServer(brain)
        resp = server.handle_request({
            "jsonrpc": "2.0", "method": "tools/call", "id": 4,
            "params": {"name": "nope", "arguments": {}},
        })
        assert "error" in resp
        assert resp["id"] == 4

    def test_unknown_method(self, brain):
        server = BrainMCPServer(brain)
        resp = server.handle_request({"jsonrpc": "2.0", "method": "bogus/method", "id": 5})
        assert resp["error"]["code"] == -32601
