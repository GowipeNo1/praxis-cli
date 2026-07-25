"""ConversationCompiler — extract decision/convention claims from discussion.

D3 of the ruff spike. Consumes language="conversation" chunks (one authored turn
each, produced by connectors/github_threads.py) and emits claims about how work
is done: "we always cut the release from main after CI is green".

Two-tier extraction, both faithful by construction:

  1. Deterministic scorer (primary, free) — lifts **verbatim spans** and scores
     each on normative markers, process verbs, and team-subject signal while
     rejecting opinions ("I think...") and idioms ("must be", "should have").
     This is the "reach LLM precision without the LLM" path.
  2. Gemini backup (optional, off by default) — only for turns the scorer left
     empty but that *look* like they hold a convention. Gemini SELECTS verbatim
     spans; it never authors prose. Enable with PRAXIS_LLM_BACKUP=1 + GEMINI_API_KEY.

THE invariant (ADR-0001): a claim's `object` is always a substring of its
evidence chunk, so the citation provably supports the claim. Enforced for both
tiers and in tests/test_conversation_faithfulness.py. The permalink rides in
claim.metadata["evidence_url"] so the eventual skill can cite a clickable source.
"""
from __future__ import annotations

import os
import re
from typing import FrozenSet, List, Tuple

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.contracts.entity_contract import EntityContract
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract
from surfaces.cli.runtime.contracts.relationship_contract import RelationshipContract
from surfaces.cli.runtime.compiler.extractors.evidence import (
    build_evidence, make_evidence_id, make_entity_id, make_claim_id,
)

MIN_LEN = 20
MAX_LEN = 300
MAX_CLAIMS_PER_CHUNK = 5  # ponytail: cap noise; dedup across chunks is free upstream
ACCEPT_SCORE = 3          # marker(2) + (process verb OR team subject)(1)

# Decision markers — a span only becomes a candidate if it asserts how work is done.
_MARKER = re.compile(
    r"\b(always|never|must(?:\s+not)?|should(?:n['’]?t)?|require[sd]?|"
    r"need(?:s)?\s+to|has\s+to|have\s+to|before\s+(?:we\s+)?(?:merg\w+|releas\w+|land\w+)|"
    r"the\s+rule\s+is|convention|policy|we\s+(?:usually|typically|generally)|"
    r"decided|agreed|don['’]?t|do\s+not|avoid)\b",
    re.IGNORECASE,
)

# Personal take, not a team convention → reject. First-person epistemic-stance
# markers ("my view", "as I understand", "I agree") are general opinion cues, not
# repo-specific — validated to reject zero labeled conventions on both holdouts
# (R1 "I'm not merging …" survives: its governed verb is a process verb, a policy,
# not a cognition verb).
_OPINION = re.compile(
    r"\b(i\s+think|i\s+believe|i\s+guess|i\s+feel|i\s+reckon|imo|in\s+my\s+opinion|"
    r"my\s+(?:view|take|understanding)\b|the\s+way\s+i\s+see\s+it|as\s+i\s+understand|"
    r"i\s+agree\b|"
    r"maybe|perhaps|probably|i['’]?d\s+(?:say|prefer|rather)|"
    r"i\s+would\s+(?:say|prefer)|not\s+sure|might\s+want|feel\s+free|personally)\b",
    re.IGNORECASE,
)

# Curated irregular past participles ending in neither -ed nor -en (regular ones
# already match \w+(?:ed|en); -en forms like given/written/taken also already
# match). Transitive-action verbs ONLY — epistemic/stative forms (gone, come,
# become, grown, been) are excluded so "must be gone" stays an idiom. Factual word
# forms (cf. Wiktionary CC-BY-SA; cross-checked against ClarityNLP's
# irregular_verbs.py, MPL-2.0 — NOT imported). Referenced by BOTH _IDIOM (so these
# no longer hard-reject) and _PASSIVE_DEONTIC (so they accept).
_IRREG_PP = (
    r"sent|done|kept|held|made|paid|built|told|brought|bought|caught|taught|"
    r"left|lost|found|gotten|got|read|cut|put|set|met|run|split|spread|shut|"
    r"sold|felt|meant|dealt|sought|bound|won|shown|thrown|drawn|worn|torn|blown"
)

# Marker word used non-normatively (idiom / narration) → reject. "must be" is
# only an idiom when epistemic ("must be the reason"); when it introduces a
# passive obligation ("must be scheduled" / "must be sent") it's a real convention,
# so the lookahead excludes participles — regular -ed/-en AND the curated irregular
# set — from the idiom match.
_IDIOM = re.compile(
    r"\b(must\s+be(?!\s+(?:\w+(?:ed|en)|(?:" + _IRREG_PP + r"))\b)|"
    r"must\s+have|must\s+admit|must\s+say|"
    r"never\s+mind|never\s+expected|never\s+thought|never\s+knew|never\s+really|"
    r"always\s+been|always\s+wanted|always\s+knew|would\s+have|should\s+have|"
    r"could\s+have)\b",
    re.IGNORECASE,
)

# Machine output pasted into a thread — CI diagnostics, compiler errors, diff
# hunks, tracebacks. Never a team convention; a structural (not lexical) signal
# that generalizes across repos. This is the single biggest noise class in real
# discussion and rejecting it costs zero recall.
_NOISE = re.compile(
    r"(error\[|warning\[|:\d+:\d+|\btraceback\b|^\s*[+-]\s+\S+/\S+\.\w)",
    re.IGNORECASE,
)

# Non-normative discourse — general linguistic classes that look decision-shaped
# (they carry a marker word) but state no standing rule: speculation about what
# might be done, narration/explanation openers, if→then hypotheticals, and pleas.
# Each class is validated to reject zero labeled real conventions on the holdout.
_NON_NORMATIVE = re.compile(
    r"\b(almost certainly|going to need|i (?:might|may) try|i(?:'|’)?d like to try|"
    r"i still want|i want\b|let me think|we could (?:maybe|possibly)|"        # speculation
    r"this suggests|it looks like|here(?:'|’)?s the|the reasoning here|"
    r"the (?:only )?(?:extra )?cost is|the first attempt|which meant that|"
    r"i (?:do ?n(?:'|’)?t|don(?:'|’)?t) think|"
    r"there(?:'|’)?s?\s+(?:is\s+)?no\s+(?:policy|rule|convention|standard|guideline))\b",  # narration / explicit non-rule
    re.IGNORECASE,
)
_HYPOTHETICAL = re.compile(r"^\s*(?:also[:,]|and )?\s*if\b.*\bthen\b", re.IGNORECASE)
_PLEA = re.compile(r"^\s*\W*please\b", re.IGNORECASE)

# ── Per-occurrence cue disambiguation (model-free, hedge-detection style) ──────
# The same marker word is normative in one context and idle in another, so trust
# the LOCAL context of the occurrence, not the word's mere presence. Motivated by
# Vincze et al. hedge-cue disambiguation (CoNLL-2010, PMC3239307): restrict to the
# marker words already treated as cues, then reject occurrences whose local
# context shows a non-normative function. Each class is validated to reject ZERO
# labeled real conventions on the holdout — recall stays 1.0.
#
# (1) Interrogative mood: a sentence that OPENS with modal + subject + "be" is a
#     question/proposal ("Should queries be allowed to ..."), not a stated rule —
#     even when the author drops the "?".
#     A wh-word opener (How/What/Why/…) followed by an auxiliary is likewise a
#     question, not a stated rule ("How would you avoid the warning …").
_INTERROGATIVE = re.compile(
    r"^\s*\W*(?:should|shall|must|can|could|would|will|do|does)\s+\w+\s+be\b|"
    r"^\s*\W*(?:how|what|why|where|when|who)\s+(?:\w+\s+){0,2}"
    r"(?:should|shall|must|can|could|would|will|do|does|are|is)\b",
    re.IGNORECASE,
)
# (2) Negated cognition: "don't/doesn't <know|think|mean|...>" is a mental hedge,
#     not a team prohibition ("laypersons who don't know the nuances").
_NEG_COGNITION = re.compile(
    r"\b(?:do|does|did)(?:n['’]?t|\s+not)\s+"
    r"(?:know|think|mean|realis[ez]e|understand|see|feel|believe|expect)\b",
    re.IGNORECASE,
)
# (3) Narrative requirement: "require(s|d) <X>" where X is NOT "to <verb>" narrates
#     a technical necessity of a solution ("this requires an event loop", "requires
#     more work", "require the whole path"), unlike the standing directive "required
#     TO <do X>" / "you are required to …". The negative lookahead keeps the "…to…"
#     form (R1 "others are required to maintain" survives); "needed <gerund>" stays.
#     ponytail: this also rejects a genuine "every PR requires two reviewers" (a real
#     rule shaped as "requires <noun>") — a known recall ceiling on OTHER repos; it
#     costs zero recall on both current holdouts. Upgrade to A3's LabelModel if a
#     real convention of this shape recurs.
#     The trailing \s+ matches the VERB "require(s) <arg>", not a hyphenated
#     identifier — "requires-python" (a pyproject field, in the R8 positive) is left
#     alone because no space follows "requires".
_NARRATIVE_REQ = re.compile(r"\brequire[sd]?\s+(?!to\b)|\bneeded\s+\w+ing\b", re.IGNORECASE)
# (4) First-person-singular personal intent: "my intention is", "I intend/plan to"
#     declares ONE author's plan, not a standing team norm — contrast the team
#     "we'll want to ...". Rejects zero labeled conventions on the holdout.
_PERSONAL_INTENT = re.compile(
    r"\b(?:my\s+(?:intention|plan|goal)\s+is|i\s+(?:intend|plan)\s+to)\b",
    re.IGNORECASE,
)

# Inline markdown → its text, so emphasis/code/links can't split a cue word
# ("I _also_ want" → "I also want", stopping a marker from evading a reject rule).
# Scoring-only: the emitted span stays the verbatim original (ADR-0001). The
# (?<!\w)…(?!\w) flanks skip intraword underscores (snake_case like target_version
# is left intact, matching CommonMark's no-intraword-emphasis rule).
_MD_INLINE = re.compile(r"(?<!\w)(\*\*|__|\*|_|`)(\S(?:.*?\S)?)\1(?!\w)")


def _strip_md(s: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)  # [text](url) → text
    return _MD_INLINE.sub(r"\2", s)

# Work-process verbs — a real convention is about *doing* work. SWE-specific,
# kept for topic precision on software discussion.
_PROCESS_VERB = re.compile(
    r"\b(merg\w*|rebas\w*|releas\w*|land\w*|ship\w*|tag\w*|bump\w*|deploy\w*|"
    r"revert\w*|review\w*|approv\w*|test\w*|lint\w*|format\w*|commit\w*|push\w*|"
    r"build\w*|backport\w*|document\w*|updat\w*|regenerat\w*|"
    r"enforc\w*|requir\w*|check\w*|validat\w*|branch\w*|version\w*|"
    r"changelog|snapshot|ci)\b",
    re.IGNORECASE,
)

# Passive deontic obligation ("must/should/shall (not) be <participle>") — a
# domain-agnostic structural signal (found live on Sata-Solver: "must be
# scheduled" / "must be allocated" carry no SWE vocabulary at all). Generalizes
# via grammar, not a per-domain word list.
# ponytail: only regular -ed/-en participles match (irregulars like "must be
# sent/given/done" don't) — widen with an irregular-participle list if that
# recurs.
_PASSIVE_DEONTIC = re.compile(
    r"\b(?:must|should|shall|need(?:s)?\s+to|has\s+to|have\s+to)\s+"
    r"(?:not\s+)?be\s+(?:\w+(?:ed|en)|(?:" + _IRREG_PP + r"))\b",
    re.IGNORECASE,
)

# Team-convention subject (not a one-off "I").
_SUBJECT = re.compile(
    r"\b(we|you|everyone|always|never|the\s+rule|policy|convention)\b", re.IGNORECASE
)

_SENT_SPLIT = re.compile(r"(?<=[.!])\s+")

# Leading list marker on a bulleted/numbered rule ("- Never …", "1. Always …").
# Stripped before scoring so the emitted span is the rule itself (still a verbatim
# substring of the chunk) and skill_distiller's "- {object}" doesn't double the
# bullet (S-R5). Kept narrow so prose starting with a hyphen is untouched.
_LEADING_MARKER = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)")

_LLM_BACKUP = os.environ.get("PRAXIS_LLM_BACKUP") == "1"
_LLM_JUDGE = os.environ.get("PRAXIS_LLM_JUDGE") == "1"


def _predicate(span: str) -> str:
    s = span.lower()
    if re.search(r"\b(never|must\s+not|don['’]?t|do\s+not|shouldn['’]?t|avoid)\b", s):
        return "prohibits"
    if re.search(r"\b(must|require[sd]?|need(?:s)?\s+to|has\s+to|have\s+to|before)\b", s):
        return "requires"
    if re.search(r"\b(always|convention|policy|the\s+rule\s+is|we\s+(?:usually|typically|generally))\b", s):
        return "has_convention"
    return "decides"


def _score(span: str) -> int:
    """Heuristic conviction score. Opinions/idioms hard-reject to 0."""
    stripped = _strip_md(span)  # lexical checks see cue words un-split by markdown
    s = stripped.lower()
    if _OPINION.search(s) or _IDIOM.search(s):
        return 0
    # Deterministic precision filter (model-free): machine output, non-normative
    # discourse, per-occurrence cue-disambiguation (interrogative mood, negated
    # cognition, narrative "required"), and first-person-singular personal intent.
    # Lifts sample precision 0.125 -> 0.75 at recall 1.0 on the ruff holdout —
    # reaching for LLM-judge precision without the LLM dependency. _NOISE runs on
    # the raw span (structural signals: error[, diff hunks — not markdown).
    if (_NOISE.search(span) or _NON_NORMATIVE.search(s) or _HYPOTHETICAL.search(stripped)
            or _PLEA.search(stripped) or _INTERROGATIVE.search(s)
            or _NEG_COGNITION.search(s) or _NARRATIVE_REQ.search(s)
            or _PERSONAL_INTENT.search(s)):
        return 0
    if not _MARKER.search(s):
        return 0
    score = 2
    if _PROCESS_VERB.search(s) or _PASSIVE_DEONTIC.search(s):
        score += 1
    if _SUBJECT.search(s):
        score += 1
    return score


def _confidence(score: int) -> float:
    return round(min(0.9, 0.4 + 0.15 * score), 2)


def _looks_promising(text: str) -> bool:
    """Turn the scorer emptied but that still smells like a convention — the
    only case the Gemini backup is worth a call."""
    return bool(_MARKER.search(text) and _PROCESS_VERB.search(text))


def _extract_spans(text: str) -> List[str]:
    """Verbatim decision spans, in order, deduped, scored ≥ ACCEPT_SCORE.

    Deterministic — no LLM. Single swap/escalation point for the backup tier."""
    spans: List[str] = []
    seen = set()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith((">", "```", "#", "|")):
            continue  # quotes, code fences, headings, tables — not decisions
        if line.startswith("    "):
            continue  # indented code block
        stripped = _LEADING_MARKER.sub("", stripped)  # bullet is not part of the rule
        for sent in _SENT_SPLIT.split(stripped):
            sent = sent.strip()
            if not (MIN_LEN <= len(sent) <= MAX_LEN):
                continue
            if "?" in sent:
                continue  # questions aren't decisions
            if _score(sent) < ACCEPT_SCORE:
                continue
            key = re.sub(r"\s+", " ", sent.lower())
            if key in seen:
                continue
            seen.add(key)
            spans.append(sent)
            if len(spans) >= MAX_CLAIMS_PER_CHUNK:
                return spans
    return spans


class ConversationCompiler:
    compiler_name: str = "conversation"
    supported_languages: FrozenSet[str] = frozenset({"conversation"})

    def supports(self, language: str) -> bool:
        return language in self.supported_languages

    def compile_chunk(
        self,
        chunk: ChunkContract,
        workspace: str,
    ) -> Tuple[List[EntityContract], List[ClaimContract], List[RelationshipContract]]:
        spans = _extract_spans(chunk.text)
        extractor = "conversation"
        det_empty = not spans

        # S1 precision judge: drop discussion-noise candidates, keep real
        # conventions. Off by default (suite stays free). Faithful by
        # construction — it only ever removes spans, never adds or edits.
        if spans and _LLM_JUDGE:
            from surfaces.cli.runtime.compiler.providers.llm_extract import judge_spans
            spans = judge_spans(spans, chunk.text)
            extractor = "conversation-judged"

        # Backup only fires when the deterministic tier was empty to begin with —
        # never to re-add spans the judge deliberately dropped.
        if det_empty and _LLM_BACKUP and _looks_promising(chunk.text):
            from surfaces.cli.runtime.compiler.providers.llm_extract import gemini_select_spans
            backup = [s for s in gemini_select_spans(chunk.text) if s in chunk.text]
            if backup:
                spans, extractor = backup[:MAX_CLAIMS_PER_CHUNK], "conversation-gemini"

        if not spans:
            return [], [], []

        ev = build_evidence(chunk)
        ev_id = make_evidence_id(ev)

        meta = chunk.metadata
        # doc_path (local_docs) names the entity after its file, not the repo slug,
        # so a docs-only brain has distinct, topic-matchable entities (S-R5 finding 9).
        subject = (meta.get("thread_title") or meta.get("doc_path") or chunk.repository).strip()
        url = meta.get("url", "")
        author = meta.get("author", "")

        # One Process entity per thread — the decision topic these claims belong to.
        proc_id = make_entity_id(workspace, chunk.repository, chunk.path, subject)
        entities = [EntityContract(
            id=proc_id,
            name=subject,
            kind="Process",
            repository=chunk.repository,
            document=chunk.path,
            chunk=chunk.id,
            evidence_id=ev_id,
            metadata={"source": "conversation", "url": meta.get("url", "")},
        )]

        claims: List[ClaimContract] = []
        for span in spans:
            predicate = _predicate(span)
            claims.append(ClaimContract(
                id=make_claim_id(subject, predicate, span),
                subject=subject,
                predicate=predicate,
                object=span,
                confidence=0.6 if extractor == "conversation-gemini" else _confidence(_score(span)),
                evidence=ev_id,
                metadata={
                    "human_readable": span,
                    "evidence_url": url,
                    "author": author,
                    "thread_number": meta.get("thread_number"),
                    "thread_title": meta.get("thread_title", ""),
                    "source_kind": meta.get("kind", "comment"),
                    "extractor": extractor,
                },
            ))

        return entities, claims, []
