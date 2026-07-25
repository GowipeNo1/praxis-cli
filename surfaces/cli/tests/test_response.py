"""Unit tests — AIResponse, Citation, ResponseAction, ResponseClass,
ResponseValidator, ResponseParser, ConfidenceScorer, ResponseClassifier,
ResponseRouter.
"""
import pytest
from unittest.mock import MagicMock

from surfaces.cli.runtime.response.contracts.ai_response import (
    AIResponse, Citation, ResponseAction, ResponseClass,
)
from surfaces.cli.runtime.response.contracts.response_query import ResponseQuery
from surfaces.cli.runtime.response.validator import ResponseValidator
from surfaces.cli.runtime.response.parser import ResponseParser
from surfaces.cli.runtime.response.confidence import ConfidenceScorer
from surfaces.cli.runtime.response.classifier import ResponseClassifier
from surfaces.cli.runtime.response.router import ResponseRouter


# ── ResponseClass ─────────────────────────────────────────────────────────────
class TestResponseClass:
    def test_values(self):
        assert ResponseClass.INFORMATIONAL == "INFORMATIONAL"
        assert ResponseClass.ACTIONABLE    == "ACTIONABLE"
        assert ResponseClass.AMBIGUOUS     == "AMBIGUOUS"
        assert ResponseClass.ERROR         == "ERROR"


# ── Citation ──────────────────────────────────────────────────────────────────
class TestCitation:
    def test_construction(self):
        c = Citation(source="knowledge", reference="auth.py", excerpt="uses JWT")
        assert c.source == "knowledge"

    def test_to_dict(self):
        d = Citation("memory", "rec-1", "excerpt").to_dict()
        assert d["source"] == "memory"
        assert d["reference"] == "rec-1"


# ── ResponseAction ────────────────────────────────────────────────────────────
class TestResponseAction:
    def test_construction(self):
        a = ResponseAction(action_type="remember", payload={"key": "val"})
        assert a.action_type == "remember"

    def test_to_dict(self):
        d = ResponseAction("trigger_workflow").to_dict()
        assert d["action_type"] == "trigger_workflow"
        assert d["payload"] == {}


# ── AIResponse ────────────────────────────────────────────────────────────────
class TestAIResponse:
    def _make(self):
        return AIResponse(
            raw_text="The answer is here.",
            answer="The answer is here.",
            confidence=0.8,
            connector_id="local",
            model="llama3",
            question="What is auth?",
            duration_ms=50,
            dry_run=True,
        )

    def test_construction(self):
        r = self._make()
        assert r.confidence == 0.8
        assert r.classification == ResponseClass.INFORMATIONAL
        assert r.citations == []
        assert r.actions == []
        assert r.routed_to == []

    def test_to_dict(self):
        d = self._make().to_dict()
        assert d["connector_id"] == "local"
        assert d["classification"] == "INFORMATIONAL"
        assert "citations" in d
        assert "structured_data" in d


# ── ResponseQuery ─────────────────────────────────────────────────────────────
class TestResponseQuery:
    def test_defaults(self):
        q = ResponseQuery(question="test?")
        assert q.connector_id == "local"
        assert q.dry_run is True
        assert q.confidence_threshold == 0.5
        assert q.enable_routing is True

    def test_to_dict(self):
        d = ResponseQuery(question="q?").to_dict()
        assert d["question"] == "q?"
        assert d["enable_routing"] is True


# ── ResponseValidator ─────────────────────────────────────────────────────────
class TestResponseValidator:
    def test_valid_normal(self):
        v = ResponseValidator()
        assert v.validate("Authentication is implemented in auth_service.py.") is True

    def test_valid_dry_run(self):
        v = ResponseValidator()
        assert v.validate("[DRY RUN — Local/llama3] I would respond here.") is True

    def test_invalid_empty(self):
        v = ResponseValidator()
        assert v.validate("") is False
        assert v.validate("   ") is False

    def test_invalid_refusal(self):
        v = ResponseValidator()
        assert v.validate("I'm unable to help with that request.") is False

    def test_invalid_cannot_provide(self):
        v = ResponseValidator()
        assert v.validate("I can't provide that information.") is False

    def test_extract_error_found(self):
        v = ResponseValidator()
        result = v.extract_error("Sorry, as an AI language model I cannot help.")
        assert result is not None
        assert len(result) > 0

    def test_extract_error_not_found(self):
        v = ResponseValidator()
        result = v.extract_error("Authentication uses JWT tokens in auth.py.")
        assert result is None


# ── ConfidenceScorer ──────────────────────────────────────────────────────────
class TestConfidenceScorer:
    def test_empty_returns_zero(self):
        assert ConfidenceScorer().score("") == 0.0

    def test_dry_run_has_no_confidence(self):
        # A dry run calls no model, so there is nothing to be confident about. This
        # used to return a hardcoded 0.75 that `praxis ask` rendered as
        # "Confidence : 0.75 (MEDIUM)" — a fabricated number shown as a measurement.
        score = ConfidenceScorer().score("[DRY RUN — Local] stub response here.")
        assert score == 0.0

    def test_assertive_text_higher(self):
        assertive = "Authentication is implemented in auth_service.py. It is clearly defined there."
        hedging   = "Authentication might possibly be somewhere, I think, but I'm not sure."
        s1 = ConfidenceScorer().score(assertive)
        s2 = ConfidenceScorer().score(hedging)
        assert s1 > s2

    def test_score_in_range(self):
        for text in ["hello", "maybe it might possibly be uncertain", "is are was were confirmed"]:
            s = ConfidenceScorer().score(text)
            assert 0.0 <= s <= 1.0

    def test_very_short_lower_confidence(self):
        short = "Yes."
        long  = "Authentication is implemented in auth_service.py using JWT tokens. It is clearly defined in the security module and is confirmed to be working."
        assert ConfidenceScorer().score(long) >= ConfidenceScorer().score(short)


# ── ResponseParser ────────────────────────────────────────────────────────────
class TestResponseParser:
    def _pkg(self, knowledge=None, memory=None, policies=None):
        pkg = MagicMock()
        pkg.knowledge = knowledge or []
        pkg.memory = memory or []
        pkg.policies = policies or []
        return pkg

    def test_clean_answer_strips_dry_run(self):
        p = ResponseParser()
        raw = "[DRY RUN — Claude] The answer is here."
        assert p.clean_answer(raw) == "The answer is here."

    def test_clean_answer_normal(self):
        p = ResponseParser()
        assert p.clean_answer("  hello  ") == "hello"

    def test_clean_answer_collapses_newlines(self):
        p = ResponseParser()
        result = p.clean_answer("line1\n\n\n\nline2")
        assert "\n\n\n" not in result

    def test_parse_citations_knowledge(self):
        p = ResponseParser()
        pkg = self._pkg(knowledge=[{"content": "authentication uses JWT tokens", "path": "auth.py"}])
        citations = p.parse_citations("JWT is used for authentication.", pkg)
        assert any(c.reference == "auth.py" for c in citations)

    def test_parse_citations_memory(self):
        p = ResponseParser()
        pkg = self._pkg(memory=[{"source": "compiler", "memory_type": "OBSERVATION", "record_id": "rec-1"}])
        citations = p.parse_citations("The compiler ran last night.", pkg)
        assert any(c.source == "memory" for c in citations)

    def test_parse_citations_policy(self):
        p = ResponseParser()
        pkg = self._pkg(policies=[{"policy_id": "SEC001", "passed": False}])
        citations = p.parse_citations("SEC001 is violated here.", pkg)
        assert any(c.reference == "SEC001" for c in citations)

    def test_parse_citations_no_match(self):
        p = ResponseParser()
        pkg = self._pkg()
        assert p.parse_citations("random text with no matches", pkg) == []

    def test_parse_citations_deduplicated(self):
        p = ResponseParser()
        pkg = self._pkg(knowledge=[
            {"content": "auth uses JWT tokens", "path": "auth.py"},
            {"content": "auth is cool", "path": "auth.py"},
        ])
        cites = p.parse_citations("auth JWT tokens mentioned here.", pkg)
        refs = [c.reference for c in cites]
        assert refs.count("auth.py") == 1

    def test_parse_actions_remember(self):
        p = ResponseParser()
        actions = p.parse_actions("Please save this decision for later.")
        assert any(a.action_type == "remember" for a in actions)

    def test_parse_actions_workflow(self):
        p = ResponseParser()
        actions = p.parse_actions("You should run workflow now.")
        assert any(a.action_type == "trigger_workflow" for a in actions)

    def test_parse_actions_policy(self):
        p = ResponseParser()
        actions = p.parse_actions("This violates a policy in the system.")
        assert any(a.action_type == "evaluate_policy" for a in actions)

    def test_parse_actions_none(self):
        p = ResponseParser()
        assert p.parse_actions("Authentication is in auth.py.") == []

    def test_parse_actions_no_duplicates(self):
        p = ResponseParser()
        actions = p.parse_actions("Save this. Also please remember this fact.")
        types = [a.action_type for a in actions]
        assert len(types) == len(set(types))

    def test_parse_structured_kv(self):
        p = ResponseParser()
        text = "Status: active\nOwner: engineering\nVersion: 2.0"
        data = p.parse_structured(text)
        assert data.get("status") == "active"
        assert data.get("owner") == "engineering"

    def test_parse_structured_empty(self):
        p = ResponseParser()
        assert p.parse_structured("no key value pairs here") == {}


# ── ResponseClassifier ────────────────────────────────────────────────────────
class TestResponseClassifier:
    def test_error_on_invalid(self):
        c = ResponseClassifier()
        assert c.classify(False, 0.9, []) == ResponseClass.ERROR

    def test_ambiguous_on_low_confidence(self):
        c = ResponseClassifier()
        assert c.classify(True, 0.3, []) == ResponseClass.AMBIGUOUS

    def test_actionable_with_actions(self):
        c = ResponseClassifier()
        actions = [ResponseAction("remember")]
        assert c.classify(True, 0.8, actions) == ResponseClass.ACTIONABLE

    def test_informational_no_actions(self):
        c = ResponseClassifier()
        assert c.classify(True, 0.8, []) == ResponseClass.INFORMATIONAL

    def test_threshold_boundary(self):
        c = ResponseClassifier()
        # exactly at threshold → INFORMATIONAL (not < threshold)
        assert c.classify(True, 0.5, []) == ResponseClass.INFORMATIONAL
        # just below → AMBIGUOUS
        assert c.classify(True, 0.499, []) == ResponseClass.AMBIGUOUS


# ── ResponseRouter ────────────────────────────────────────────────────────────
class TestResponseRouter:
    def _mock_memory(self):
        m = MagicMock()
        m.remember = MagicMock()
        return m

    def test_remember_records_to_memory(self):
        mem = self._mock_memory()
        router = ResponseRouter(memory_service=mem)
        actions = [ResponseAction("remember", {"trigger_text": "save this"})]
        routed = router.route(actions, "answer text", "ws1")
        assert "remember" in routed
        mem.remember.assert_called_once()

    def test_trigger_workflow_logs_intent(self):
        mem = self._mock_memory()
        router = ResponseRouter(memory_service=mem)
        actions = [ResponseAction("trigger_workflow", {"trigger_text": "run workflow"})]
        routed = router.route(actions, "run workflow now", "ws1")
        assert "trigger_workflow" in routed
        call_kwargs = mem.remember.call_args[1]
        assert "pending_operator_approval" in str(call_kwargs)

    def test_evaluate_policy_logs_intent(self):
        mem = self._mock_memory()
        router = ResponseRouter(memory_service=mem)
        actions = [ResponseAction("evaluate_policy", {"trigger_text": "policy breach"})]
        routed = router.route(actions, "policy breach detected", "ws1")
        assert "evaluate_policy" in routed
        call_kwargs = mem.remember.call_args[1]
        assert "pending_operator_review" in str(call_kwargs)

    def test_no_memory_service_no_crash(self):
        router = ResponseRouter(memory_service=None)
        actions = [ResponseAction("remember")]
        routed = router.route(actions, "text", "ws1")
        assert "remember" in routed

    def test_unknown_action_skipped(self):
        router = ResponseRouter()
        actions = [ResponseAction("unknown_action")]
        routed = router.route(actions, "text", "ws1")
        assert routed == []

    def test_memory_failure_does_not_raise(self):
        mem = self._mock_memory()
        mem.remember.side_effect = RuntimeError("memory down")
        router = ResponseRouter(memory_service=mem)
        actions = [ResponseAction("remember")]
        routed = router.route(actions, "text", "ws1")
        assert "remember" in routed   # didn't crash

    # Coverage completion: lines 56, 68-69, 88-89

    def test_trigger_workflow_no_memory_service_no_crash(self):
        """Cover line 56: _handle_trigger_workflow with memory_svc=None."""
        router = ResponseRouter(memory_service=None)
        actions = [ResponseAction("trigger_workflow")]
        routed = router.route(actions, "text", "ws1")
        assert "trigger_workflow" in routed

    def test_evaluate_policy_no_memory_service_no_crash(self):
        """Cover policy handler with memory_svc=None."""
        router = ResponseRouter(memory_service=None)
        actions = [ResponseAction("evaluate_policy")]
        routed = router.route(actions, "text", "ws1")
        assert "evaluate_policy" in routed

    def test_trigger_workflow_memory_failure_does_not_raise(self):
        """Cover lines 68-69: _handle_trigger_workflow except branch."""
        mem = self._mock_memory()
        mem.remember.side_effect = RuntimeError("db down")
        router = ResponseRouter(memory_service=mem)
        actions = [ResponseAction("trigger_workflow")]
        routed = router.route(actions, "text", "ws1")
        assert "trigger_workflow" in routed

    def test_evaluate_policy_memory_failure_does_not_raise(self):
        """Cover lines 88-89: _handle_evaluate_policy except branch."""
        mem = self._mock_memory()
        mem.remember.side_effect = RuntimeError("db down")
        router = ResponseRouter(memory_service=mem)
        actions = [ResponseAction("evaluate_policy")]
        routed = router.route(actions, "text", "ws1")
        assert "evaluate_policy" in routed

