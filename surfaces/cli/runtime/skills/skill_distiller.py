"""Skill distiller (D4) — surviving claims → one certified SKILL.md per topic.

Per ADR-0002 the distiller COMPOSES and CITES; it never authors normative content.
Each drafted step is a verbatim claim `object` with its permalink, so a certified
skill inherits ADR-0001 faithfulness by construction. No LLM here — the S1 judge
is the upstream precision filter (conversation.py, PRAXIS_LLM_JUDGE=1); drafting is
deterministic and key-independent.

Pipeline: cluster_claims -> draft_skill -> critique_skill -> render_skill.
  cluster    group claims by normalized topic; drop thin clusters; merge
             near-duplicate spans (stdlib difflib — never python-Levenshtein).
  draft      steps = surviving claim objects, grouped by predicate.
  critique   list faithfulness violations (a step with no permalink is [uncited]).
  render     SKILL.md text; uncited steps rendered `[uncited]`, which blocks approve.
"""
from __future__ import annotations

import heapq
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Dict, List

from surfaces.cli.runtime.contracts.claim_contract import ClaimContract

MIN_CLUSTER_CLAIMS = 2   # a single-claim topic isn't a skill
NEAR_DUP_RATIO = 0.85    # difflib ratio at/above which two spans are the same rule
MAX_STEPS = 12           # ponytail: keep a skill readable; strongest claims first
UNCITED = "[uncited]"
SUBSPLIT_MIN = 6         # only content-subsplit a topic group at least this large
SUBSPLIT_SIM = 0.2       # token-Jaccard threshold for a same-topic edge (calibrated
                         # by the two-sided over-fragmentation test — not a paper constant)

# Function words folded out before content-similarity — a shared "the"/"we"/"must"
# says nothing about topic. Small on purpose (zero-dep; no NLTK stopword corpus).
# The second line is the normative-marker family + hyper-generic verbs: these are
# shared across EVERY convention regardless of topic, so leaving them in makes
# single-linkage chain unrelated rules into one glob (observed: a 74-claim "never"
# component on the praxis probe). Excluding them keeps components topic-coherent.
_STOP = frozenset(
    "the a an of to and or is are be been being was were we you they it this that "
    "for on in with as at by from our your their its not no all any can will would "
    "should must may might have has had do does did if then than so when while into "
    "onto out up down over under after before only just also every each some most "
    "more less which who whom whose what where how why "
    "never always require requires required requiring shall need needs needed "
    "avoid ensure ensures don doesn isn aren wasn cannot cant use uses used using "
    "make makes made get gets got add added set sets run runs".split()
)

# Synonym / abbreviation canonicalization for the content-similarity graph, so
# "CI" and "continuous integration" share tokens (lexical Jaccard alone can't see
# it — and _content_tokens otherwise drops <=3-char tokens, discarding CI/PR/DB
# entirely). Curated closed set — the functional-relations pattern, NOT an
# embedding (zero-dep, deterministic, model-free; a local embedding would
# generalize but adds a model to a model-free path — deliberately declined).
# Abbreviations expand to their full-form tokens (an abbrev text then overlaps a
# spelled-out one); single-word synonyms collapse to one canonical. Grow as real
# corpora surface misses. Ceiling: only curated pairs, not arbitrary synonyms.
_CANON: Dict[str, frozenset] = {
    "ci": frozenset({"ci", "continuous", "integration"}),
    "cd": frozenset({"cd", "continuous", "delivery"}),
    "pr": frozenset({"pr", "pull", "request"}),
    "prs": frozenset({"pr", "pull", "request"}),
    "mr": frozenset({"mr", "merge", "request"}),
    "vcs": frozenset({"vcs", "version", "control"}),
    "repository": frozenset({"repo"}), "repo": frozenset({"repo"}), "repos": frozenset({"repo"}),
    "documentation": frozenset({"docs"}), "docs": frozenset({"docs"}), "doc": frozenset({"docs"}),
    "configuration": frozenset({"config"}), "config": frozenset({"config"}), "cfg": frozenset({"config"}),
    "dependency": frozenset({"dep"}), "dependencies": frozenset({"dep"}), "deps": frozenset({"dep"}),
    "database": frozenset({"db"}), "db": frozenset({"db"}),
    "environment": frozenset({"env"}), "env": frozenset({"env"}), "envs": frozenset({"env"}),
    "directory": frozenset({"dir"}), "dir": frozenset({"dir"}), "directories": frozenset({"dir"}),
}

# predicate -> (section heading, order). requires/prohibits/convention/decision.
_SECTIONS = {
    "requires": ("Requirements", 0),
    "prohibits": ("Prohibitions", 1),
    "has_convention": ("Conventions", 2),
    "decides": ("Decisions", 3),
}


@dataclass
class SkillStep:
    predicate: str
    object: str          # verbatim claim object — never authored
    evidence_url: str    # permalink; "" => uncited


@dataclass
class Cluster:
    topic: str                        # human-readable (original subject)
    claims: List[ClaimContract]
    verbs: frozenset = field(default_factory=frozenset)  # process-verb signature


@dataclass
class SkillDraft:
    name: str            # kebab-case slug (frontmatter name)
    topic: str
    description: str
    steps: List[SkillStep]


def _normalize_topic(subject: str) -> str:
    """Fold bracket tags ('[ty]', '[red-knot]'), punctuation, and case so
    rephrasings of one thread title cluster together."""
    s = re.sub(r"\[[^\]]*\]", " ", subject)      # drop leading tags
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())    # punctuation -> space
    return re.sub(r"\s+", " ", s).strip()


_PROCESS_VERB = re.compile(
    r"\b(merg\w*|rebas\w*|releas\w*|land\w*|ship\w*|tag\w*|deploy\w*|revert\w*|"
    r"review\w*|approv\w*|test\w*|lint\w*|format\w*|commit\w*|push\w*|build\w*|"
    r"document\w*|version\w*|branch\w*|changelog|snapshot|ci)\b",
    re.IGNORECASE,
)


def _verbs(text: str) -> frozenset:
    return frozenset(m.group(0).lower() for m in _PROCESS_VERB.finditer(text))


def _slug(topic: str) -> str:
    norm = _normalize_topic(topic)
    slug = re.sub(r"\s+", "-", norm)[:60].strip("-")
    return slug or "skill"


def _content_tokens(text: str) -> set:
    """Topic-bearing tokens: content words minus function words, with abbreviations
    and synonyms canonicalized via _CANON (so 'CI' and 'continuous integration'
    share tokens). NOT `difflib`, which rewards surface char overlap."""
    out: set = set()
    for w in _WORD.findall(text.lower()):
        if w in _STOP:
            continue
        if w in _CANON:
            out |= _CANON[w]
        elif len(w) > 2:
            out.add(w)
    return out


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _subsplit(members: List[ClaimContract]) -> List[List[ClaimContract]]:
    """Split a large, heterogeneous topic group into content-coherent components via
    AVERAGE-LINKAGE agglomerative clustering (UPGMA) over token-Jaccard, cut at
    SUBSPLIT_SIM. Deterministic, no k, stdlib. Average linkage merges two clusters
    only when the MEAN similarity across all cross-pairs clears the threshold, so a
    single weak edge can't chain unrelated rules together (the failure mode of the
    earlier connected-components/single-linkage pass). Lance-Williams incremental
    update + a lazy-deletion heap keep it ~O(n^2 log n) — no numpy/scipy.

    Returns [members] UNCHANGED unless the group is large AND splits into >=2
    components of >= MIN_CLUSTER_CLAIMS that together keep most claims — so we never
    'clean up' by stranding claims in dropped singletons."""
    n = len(members)
    if n < SUBSPLIT_MIN:
        return [members]
    toks = [_content_tokens(c.object) for c in members]

    # d[a][b] = current average-linkage similarity between clusters a and b.
    d: Dict[int, Dict[int, float]] = {i: {} for i in range(n)}
    heap: list = []
    for i in range(n):
        for j in range(i + 1, n):
            s = _jaccard(toks[i], toks[j])
            d[i][j] = d[j][i] = s
            if s >= SUBSPLIT_SIM:
                heapq.heappush(heap, (-s, i, j))  # tuple order → deterministic tie-break

    size = {i: 1 for i in range(n)}
    membs: Dict[int, List[int]] = {i: [i] for i in range(n)}
    alive = set(range(n))
    nxt = n
    while heap:
        neg, a, b = heapq.heappop(heap)
        if a not in alive or b not in alive:
            continue  # stale (an endpoint already merged away)
        if -neg < SUBSPLIT_SIM:
            break  # best remaining valid pair is below the cut → stop merging
        u = nxt
        nxt += 1
        su = size[a] + size[b]
        size[u] = su
        membs[u] = membs[a] + membs[b]
        alive.discard(a)
        alive.discard(b)
        d[u] = {}
        for k in alive:  # order-independent: UPGMA weighted average
            avg = (size[a] * d[a].get(k, 0.0) + size[b] * d[b].get(k, 0.0)) / su
            d[u][k] = d[k][u] = avg
            if avg >= SUBSPLIT_SIM:
                heapq.heappush(heap, (-avg, min(u, k), max(u, k)))
        alive.add(u)
        for k in list(d[a]):
            d[k].pop(a, None)
        for k in list(d[b]):
            d[k].pop(b, None)
        d.pop(a, None)
        d.pop(b, None)

    comps = sorted((sorted(membs[cid]) for cid in alive), key=lambda m: m[0])
    parts = [[members[i] for i in comp] for comp in comps]
    usable = [p for p in parts if len(p) >= MIN_CLUSTER_CLAIMS]
    if len(usable) >= 2 and sum(len(p) for p in usable) >= 0.6 * n:
        return usable
    return [members]


def _component_label(base: str, claims: List[ClaimContract]) -> str:
    """Disambiguate a split component's topic by its most common content token, so
    two components under one subject don't collide on skill name (_slug). Ties break
    alphabetically — NOT by set-iteration order, which is hash-seed-dependent."""
    from collections import Counter
    cnt = Counter(w for c in claims for w in _content_tokens(c.object))
    if not cnt:
        return base
    top = max(cnt.values())
    token = min(t for t, n in cnt.items() if n == top)  # deterministic tie-break
    return f"{base} {token}"


def cluster_claims(claims: List[ClaimContract]) -> List[Cluster]:
    """Group claims by normalized topic; drop clusters below MIN_CLUSTER_CLAIMS;
    content-subsplit oversized heterogeneous groups (see _subsplit).

    Deterministic: clusters are ordered by (descending claim count, topic) and the
    claims within each keep their first-seen order regardless of input order."""
    groups: Dict[str, List[ClaimContract]] = {}
    labels: Dict[str, str] = {}       # norm-key -> first-seen human topic
    order: Dict[str, int] = {}        # stable first-seen index per claim id
    for i, c in enumerate(claims):
        key = _normalize_topic(c.subject)
        if not key:
            continue
        groups.setdefault(key, []).append(c)
        labels.setdefault(key, c.subject)
        order.setdefault(c.id, i)

    clusters = []
    for key, members in groups.items():
        if len(members) < MIN_CLUSTER_CLAIMS:
            continue
        members = sorted(members, key=lambda c: order[c.id])
        parts = _subsplit(members)
        for part in parts:
            verbs = frozenset().union(*(_verbs(c.object) for c in part)) if part else frozenset()
            topic = labels[key] if len(parts) == 1 else _component_label(labels[key], part)
            clusters.append(Cluster(topic=topic, claims=part, verbs=verbs))
    # strongest (most claims) first; topic breaks ties for stable ordering
    clusters.sort(key=lambda cl: (-len(cl.claims), _normalize_topic(cl.topic)))
    # Guarantee unique slugs: a split subject can yield two components with the same
    # top content token (e.g. two "praxis data" clusters), which would collide on
    # skill filename and silently overwrite a draft in write_drafts. Suffix the
    # 2nd+ occurrence deterministically (also covers pre-existing cross-subject
    # slug collisions).
    seen: Dict[str, int] = {}
    for cl in clusters:
        n = seen.get(_slug(cl.topic), 0) + 1
        seen[_slug(cl.topic)] = n
        if n > 1:
            cl.topic = f"{cl.topic} {n}"
    return clusters


def _dedup_near(claims: List[ClaimContract]) -> List[ClaimContract]:
    """Drop near-duplicate spans (difflib ratio >= NEAR_DUP_RATIO). First wins."""
    kept: List[ClaimContract] = []
    for c in claims:
        norm = re.sub(r"\s+", " ", c.object.lower()).strip()
        if any(SequenceMatcher(None, norm, re.sub(r"\s+", " ", k.object.lower()).strip()).ratio()
               >= NEAR_DUP_RATIO for k in kept):
            continue
        kept.append(c)
    return kept


def draft_skill(cluster: Cluster) -> SkillDraft:
    """One SkillDraft from a cluster: near-dup-merged claim objects as cited steps,
    ordered by predicate section then original order, capped at MAX_STEPS."""
    survivors = _dedup_near(cluster.claims)
    survivors.sort(key=lambda c: _SECTIONS.get(c.predicate, ("", 9))[1])
    survivors = survivors[:MAX_STEPS]

    steps = [
        SkillStep(
            predicate=c.predicate,
            object=c.object,
            evidence_url=(c.metadata or {}).get("evidence_url", "") or "",
        )
        for c in survivors
    ]

    verbs = ", ".join(sorted(v.rstrip("s") for v in cluster.verbs)[:5])
    scope = f" (covering {verbs})" if verbs else ""
    description = (
        f"Team conventions for {cluster.topic}{scope}, compiled from discussion "
        f"with evidence links. Use when working on {cluster.topic}."
    )
    return SkillDraft(
        name=_slug(cluster.topic),
        topic=cluster.topic,
        description=description,
        steps=steps,
    )


def critique_skill(draft: SkillDraft) -> List[str]:
    """Faithfulness violations. Empty list => certifiable. A step with no permalink
    is the sole violation type here — object verbatimness is guaranteed upstream
    (the object IS the claim's evidence-checked span), and re-asserted in tests."""
    return [f"uncited step: {s.object[:60]!r}" for s in draft.steps if not s.evidence_url]


def render_skill(draft: SkillDraft) -> str:
    """Render SKILL.md (agentskills.io frontmatter + cited steps). Uncited steps
    render `[uncited]` instead of a link — visible, and blocks approve."""
    lines = [
        "---",
        f"name: {draft.name}",
        f"description: {draft.description}",
        "---",
        "",
        f"# {draft.topic}",
        "",
        "Team conventions certified from discussion. Each step cites its source "
        "verbatim — nothing here was authored, only quoted and linked.",
    ]
    for pred, (heading, _) in sorted(_SECTIONS.items(), key=lambda kv: kv[1][1]):
        section = [s for s in draft.steps if s.predicate == pred]
        if not section:
            continue
        lines += ["", f"## {heading}", ""]
        for s in section:
            cite = f"[evidence]({s.evidence_url})" if s.evidence_url else UNCITED
            lines.append(f"- {s.object}")
            lines.append(f"  — {cite}")
    return "\n".join(lines) + "\n"


def is_certifiable(markdown: str) -> bool:
    """A rendered skill may be certified only if no step is uncited (ADR-0002)."""
    return UNCITED not in markdown


# ---------------------------------------------------------------------------
# Drift v0 (S5) — a certified skill goes stale when a claim contradicts it.
# Deterministic projection over claims, no LLM, no new object types.
# Two contradiction shapes, both shallow-feature (de Marneffe et al., ACL'08 —
# antonymy + numeric mismatch are the "simpler", non-inferential category):
#   1. polarity flip   — "X must be Y" vs "X must NOT be Y"
#   2. value swap       — same rule, mutually-exclusive value ("tabs" vs "spaces",
#                         "line length 88" vs "line length 100")
# Value swap fires ONLY on a curated set of *functional* attributes (one value per
# subject) — the false-positive guardrail from Ritter et al. (EMNLP'08): "we use
# pytest AND unittest" must not flag, because that attribute isn't single-valued.
# Ceiling: open-paraphrase antonyms outside the closed sets still need WordNet
# (NLTK, Apache-2.0) or an NLI cross-encoder — the model-backed escalation rung.
# ---------------------------------------------------------------------------

_NEGATION = re.compile(r"\b(not|never|no longer|cannot|can't|won't|don't|doesn't|shouldn't|mustn't|n't)\b",
                       re.IGNORECASE)
_STEP_RE = re.compile(r"^- (.+)$")
_CITE_RE = re.compile(r"^\s+— \[[^\]]*\]\((\S+)\)\s*$")

# Functional attributes with mutually-exclusive value buckets. An attribute fires
# only when its `ctx` anchor is present in BOTH texts (so we're comparing the same
# attribute) and each text draws from a DIFFERENT bucket. Curate conservatively —
# every entry is a claim that this attribute takes exactly one value per project.
_VALUE_FAMILIES = [
    ("indent-style", re.compile(r"\b(indent\w*|tab\w*|space\w*)\b", re.IGNORECASE),
     [{"tab", "tabs"}, {"space", "spaces"}]),
    ("quote-style", re.compile(r"\bquot\w*\b", re.IGNORECASE),
     [{"single"}, {"double"}]),
    ("merge-strategy", re.compile(r"\b(merg\w*|rebas\w*|squash\w*)\b", re.IGNORECASE),
     [{"merge"}, {"rebase"}, {"squash"}]),
]
# Numeric attributes: same attribute keyword in both + different number => conflict.
_NUM_ATTRS = re.compile(
    r"\b(line[\s-]?length|max[\s-]?line[\s-]?length|line[\s-]?width|"
    r"tab[\s-]?width|indent(?:ation)?[\s-]?(?:width|size))\b",
    re.IGNORECASE,
)
_NUM = re.compile(r"\b(\d+)\b")
_WORD = re.compile(r"[a-z0-9]+")


def _strip_negation(text: str) -> str:
    """Fold negation words out so two objects that differ only in polarity match."""
    stripped = _NEGATION.sub(" ", text.lower())
    return re.sub(r"[^a-z0-9]+", " ", stripped).strip()


def _has_negation(text: str) -> bool:
    return bool(_NEGATION.search(text))


def _norm_attr(text: str) -> str:
    return re.sub(r"[\s-]+", "", text.lower())


def _devalue(text: str) -> str:
    """Strip value tokens + numbers so the REMAINING rule text can be compared for
    same-subject-ness (a value swap must otherwise be the same rule)."""
    words = _WORD.findall(text.lower())
    bucket_tokens = {w for _, _, buckets in _VALUE_FAMILIES for b in buckets for w in b}
    return " ".join(w for w in words if w not in bucket_tokens and not w.isdigit())


def _values_differ(a: str, b: str) -> bool:
    """True iff a and b assign mutually-exclusive values to the same functional
    attribute — a closed-set bucket mismatch or a numeric mismatch."""
    for _, ctx, buckets in _VALUE_FAMILIES:
        if not (ctx.search(a) and ctx.search(b)):
            continue
        ta, tb = set(_WORD.findall(a.lower())), set(_WORD.findall(b.lower()))
        ba = {i for i, bk in enumerate(buckets) if ta & bk}
        bb = {i for i, bk in enumerate(buckets) if tb & bk}
        # each names exactly one bucket, and they differ. (If either names >1 —
        # "tabs and spaces both fine" — it isn't asserting a single value: skip.)
        if len(ba) == 1 and len(bb) == 1 and ba != bb:
            return True
    am, bm = _NUM_ATTRS.search(a), _NUM_ATTRS.search(b)
    if am and bm and _norm_attr(am.group(1)) == _norm_attr(bm.group(1)):
        na, nb = set(_NUM.findall(a)), set(_NUM.findall(b))
        if na and nb and na.isdisjoint(nb):
            return True
    return False


def _value_conflict(a: str, b: str) -> bool:
    """a and b contradict by value swap: they disagree on a functional attribute's
    value AND are otherwise the same rule (devalued cores near-duplicate)."""
    if not _values_differ(a, b):
        return False
    ca, cb = _devalue(a), _devalue(b)
    if not ca or not cb:
        return False
    return SequenceMatcher(None, ca, cb).ratio() >= NEAR_DUP_RATIO


def parse_skill_steps(markdown: str) -> List[SkillStep]:
    """Parse a rendered SKILL.md back into its cited steps (object + permalink).

    Mirrors render_skill's `- {object}` / `  — [evidence](url)` shape so drift can
    project over certified skills stored as markdown in a brain artifact."""
    steps: List[SkillStep] = []
    lines = markdown.splitlines()
    for i, line in enumerate(lines):
        m = _STEP_RE.match(line)
        if not m:
            continue
        url = ""
        if i + 1 < len(lines):
            c = _CITE_RE.match(lines[i + 1])
            if c:
                url = c.group(1)
        steps.append(SkillStep(predicate="", object=m.group(1), evidence_url=url))
    return steps


def _contradicts(step_obj: str, step_core: str, step_neg: bool, claim_obj: str) -> bool:
    """A claim contradicts a step by EITHER shape: polarity flip (same rule, opposite
    negation) or value swap (same rule, mutually-exclusive functional value)."""
    if _has_negation(claim_obj) != step_neg and step_core and (
        SequenceMatcher(None, step_core, _strip_negation(claim_obj)).ratio() >= NEAR_DUP_RATIO
    ):
        return True
    return _value_conflict(step_obj, claim_obj)


def detect_drift(skills: Dict[str, List[SkillStep]], claims: List[ClaimContract]) -> List[Dict]:
    """Return skills gone stale: a claim contradicts a step by polarity flip or value
    swap (see the module header). One contradiction marks a skill stale."""
    stale: List[Dict] = []
    for name, steps in skills.items():
        for step in steps:
            step_core = _strip_negation(step.object)
            step_neg = _has_negation(step.object)
            for c in claims:
                if _contradicts(step.object, step_core, step_neg, c.object):
                    stale.append({
                        "skill": name,
                        "step": step.object,
                        "contradicting_claim": c.object,
                        "claim_evidence": (c.metadata or {}).get("evidence_url", ""),
                    })
                    break
            else:
                continue
            break  # one contradiction is enough to mark the skill stale
    return stale


def distill(claims: List[ClaimContract]) -> List[SkillDraft]:
    """Full pipeline: cluster -> draft -> critique(faithfulness). Drafts that fail
    critique still return (with uncited steps intact) so `approve` — not the
    drafter — is the gate that refuses them. Ordered strongest cluster first."""
    return [draft_skill(cluster) for cluster in cluster_claims(claims)]
