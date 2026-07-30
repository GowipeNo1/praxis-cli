"""praxis skills — distill claims into certified SKILL.md files.

    praxis skills draft     cluster surviving claims -> draft one SKILL.md per topic
    praxis skills list      show drafts and certified skills
    praxis skills approve   promote a draft to certified (refuses any [uncited] step)

Drafts live under <store>/drafts, certified under <store>/certified, where <store>
is $PRAXIS_SKILLS_DIR or ./.praxis/skills. `praxis build` folds the certified store
into the sealed brain's skills/ namespace; `praxis mcp` (and the cloud gateway)
serve exactly those certified files.

Ported from the praxis compiler repo (the deterministic, third-party-LLM-free
partner path, ADR-0005): claims come from a repo's OWN markdown via local_docs,
or the cached spike threads. Faithful either way — the object of every claim is a
verbatim substring of its evidence (ADR-0001).
"""
from __future__ import annotations

import datetime
import os
from dataclasses import replace
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional

import typer

from surfaces.cli.contracts.identity_contract import UserIdentity

from praxis.distiller.skill_distiller import (
    SkillDraft,
    distill,
    is_certifiable,
    render_skill,
)

app = typer.Typer(help="Distill claims into certified, evidence-cited skills.")


@app.callback(invoke_without_command=True)
def skills_default(ctx: typer.Context) -> None:
    """List skills when run bare — `praxis skills` is what the docs and onboarding
    tell people to type, so it must show the listing, not a 'Missing command' error."""
    if ctx.invoked_subcommand is None:
        list_cmd()


# ── store layout (pure, testable) ──────────────────────────────────────────────

def skills_store() -> Path:
    env = os.environ.get("PRAXIS_SKILLS_DIR")
    if env:
        return Path(env)
    # Under ~/.praxis like the brain/config/skill_reads — NOT cwd-relative, which
    # crashed when run from an unwritable dir (e.g. C:\Windows\System32).
    from surfaces.cli.core.paths import get_praxis_dir
    return get_praxis_dir() / "skills"


def hardware_registry_path() -> Path:
    """Where this workspace records the authenticators allowed to certify (ADR-0018).

    Beside the skills store, not beside the profile: the registry answers "may
    this key certify into THIS store", so `PRAXIS_SKILLS_DIR` isolates both
    together and no second env var is needed.
    """
    return skills_store().parent / "hardware_keys.json"


def _drafts_dir(store: Path) -> Path:
    return store / "drafts"


def _certified_dir(store: Path) -> Path:
    return store / "certified"


def write_drafts(drafts: List[SkillDraft], store: Path) -> List[str]:
    """Render each draft to <store>/drafts/<name>.md. Returns the filenames."""
    out = _drafts_dir(store)
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for d in drafts:
        fname = f"{d.name}.md"
        (out / fname).write_text(render_skill(d), encoding="utf-8")
        names.append(fname)
    return names


def list_skills(store: Path) -> Dict[str, List[str]]:
    def _md(p: Path) -> List[str]:
        return sorted(f.name for f in p.glob("*.md")) if p.exists() else []
    return {"drafts": _md(_drafts_dir(store)), "certified": _md(_certified_dir(store))}


def collect_certified(store: Path) -> Dict[str, str]:
    """Every certified skill as {filename: content}, ready to fold into a brain
    artifact's `skills/` namespace via write_artifact. Empty if nothing certified."""
    cert = _certified_dir(store)
    if not cert.exists():
        return {}
    return {f.name: f.read_text(encoding="utf-8") for f in sorted(cert.glob("*.md"))}


def _approver_line(identity: UserIdentity) -> str:
    """`Name <email>` (+ `(@github)` when linked) — the human on the hook (ADR-0009)."""
    line = f"{identity.name} <{identity.email}>"
    gh = (identity.providers.get("github") or {}).get("username")
    return f"{line} (@{gh})" if gh else line


def _stamp_approval(md: str, identity: UserIdentity) -> str:
    """Inject approved_by / approved_at / device_id into the SKILL.md frontmatter,
    just above its closing `---`. The stamp travels with the file into the brain's
    skills/ namespace and is sealed by the ADR-0003 hash (ADR-0009)."""
    stamp = (
        f"approved_by: {_approver_line(identity)}\n"
        f"approved_at: {datetime.datetime.now(datetime.timezone.utc).isoformat()}\n"
        f"device_id: {identity.device_id}\n"
    )
    lines = md.splitlines(keepends=True)
    # frontmatter is the block between the first `---` and the next `---`.
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "".join(lines[:i]) + stamp + "".join(lines[i:])
    # no frontmatter (shouldn't happen for a rendered skill) — prepend one.
    return f"---\n{stamp}---\n\n{md}"


def approve_skill(
    name: str,
    store: Path,
    identity: Optional[UserIdentity],
    signer: Optional[Callable[[bytes], dict]] = None,
) -> Path:
    """Promote <store>/drafts/<name> to <store>/certified/<name>, stamping WHO
    approved it into the frontmatter (ADR-0009). Refuses any draft with an
    [uncited] step (ADR-0002) and refuses anonymous approval (no identity).
    Raises ValueError on missing draft / uncited step / no identity.

    `signer` is the ADR-0018 hardware-key seam: a callable taking the challenge
    and returning a FIDO2 assertion. Given one, the certified file carries a
    signature over its own bytes — the ADR-0009 stamp included — and the
    signature is verified BEFORE the draft is consumed, so a bad touch leaves the
    draft intact. Omitted (the default), behaviour is exactly today's."""
    if identity is None:
        raise ValueError(
            "no identity — certification records a named human approver (ADR-0002/0009). "
            "Run `praxis login` before approving."
        )
    if not name.endswith(".md"):
        name = f"{name}.md"
    src = _drafts_dir(store) / name
    if src.parent != _drafts_dir(store) or not src.exists():
        raise ValueError(f"no such draft: {name}")
    md = src.read_text(encoding="utf-8")
    if not is_certifiable(md):
        raise ValueError(
            f"{name} has an [uncited] step — fix its source evidence before approving; "
            f"certification refuses unsourced steps (ADR-0002)."
        )
    certified = _stamp_approval(md, identity)
    if signer is not None:
        certified = _sign_approval(certified, signer)
    dst = _certified_dir(store)
    dst.mkdir(parents=True, exist_ok=True)
    target = dst / name
    target.write_text(certified, encoding="utf-8")
    src.unlink()
    return target


def _sign_approval(certified: str, signer: Callable[[bytes], dict]) -> str:
    """Ask the authenticator to sign the stamped bytes, then verify what came back.

    Verifying here — before the draft is consumed — is what makes a failed touch
    a no-op rather than a half-certified skill. Raises ValueError so the CLI's
    existing error path reports it unchanged."""
    from praxis.brain.hardware_signing import (
        SignatureError,
        signing_challenge,
        stamp_signature,
        verify_signature,
    )

    try:
        signed = stamp_signature(certified, **signer(signing_challenge(certified)))
        registry = hardware_registry_path()
        verify_signature(signed, registry=registry if registry.exists() else None)
    except SignatureError as exc:
        raise ValueError(f"hardware-key signing failed, nothing certified: {exc}") from exc
    return signed


_APPROVED_BY_RE = re.compile(r"^approved_by:\s*(.+)$", re.MULTILINE)
_APPROVED_AT_RE = re.compile(r"^approved_at:\s*(\S+)", re.MULTILINE)


def _approval_of(certified: Path, name: str) -> str:
    """One-line `— approved by <who> on <date>` for `skills list`, or '' if the
    file predates ADR-0009 (no stamp)."""
    md = (certified / name).read_text(encoding="utf-8")
    who = _APPROVED_BY_RE.search(md)
    if not who:
        return ""
    when = _APPROVED_AT_RE.search(md)
    date = when.group(1)[:10] if when else "?"
    return f"  — approved by {who.group(1).strip()} on {date}"


# ── claim sourcing ──────────────────────────────────────────────────────────────

def compile_cached_threads(cache: Path, repo: str):
    """Compile cached threads -> (entities, claims). Entities deduped by id (one
    Process entity per thread). Shared by `draft` (claims only) and `build`."""
    from surfaces.cli.runtime.compiler.providers.conversation import ConversationCompiler
    from surfaces.cli.runtime.connector.connectors.github_threads import ingest

    _, chunks = ingest(cache, "ws", repo)
    comp = ConversationCompiler()
    entities, claims = {}, []
    for ch in chunks:
        ents, cl, _ = comp.compile_chunk(ch, "ws")
        for e in ents:
            entities[e.id] = e
        claims.extend(cl)
    return list(entities.values()), claims


def compile_repo_docs(repo_path, repo: str):
    """Compile a repo's own markdown docs -> (entities, claims), fully offline.

    The partner path (ADR-0005): a team's conventions come from its OWN docs with
    NO third-party LLM. Same shape as compile_cached_threads — local_docs.ingest
    feeds the identical ConversationCompiler, so faithfulness + permalinks hold."""
    from surfaces.cli.runtime.compiler.providers.conversation import ConversationCompiler
    from surfaces.cli.runtime.connector.connectors.local_docs import ingest as ingest_docs

    _, chunks = ingest_docs(repo_path, "ws", repo)
    comp = ConversationCompiler()
    entities, claims = {}, []
    for ch in chunks:
        ents, cl, _ = comp.compile_chunk(ch, "ws")
        for e in ents:
            entities[e.id] = e
        claims.extend(cl)
    return list(entities.values()), claims


def compile_repo_code(repo_path, repo: str):
    """Compile a repo's own source -> (entities, claims, relationships), offline.

    The architecture path (ADR-0005): a team's real structure (imports/inherits/
    calls/contains) from its OWN source with NO third-party LLM. Same shape as
    compile_repo_docs — local_code.ingest feeds the ast SourceCompiler, so every
    code claim is faithful (object ∈ chunk.text) and carries a file+line permalink."""
    from surfaces.cli.runtime.compiler.providers.source_ast import SourceCompiler
    from surfaces.cli.runtime.connector.connectors.local_code import ingest as ingest_code

    _, chunks = ingest_code(repo_path, "ws", repo)
    comp = SourceCompiler()
    entities, claims, relationships = {}, [], []
    for ch in chunks:
        ents, cl, rels = comp.compile_chunk(ch, "ws")
        for e in ents:
            entities[e.id] = e
        claims.extend(cl)
        relationships.extend(rels)
    # Resolve inherits edges whose target is a bare base-class NAME (source_ast can't
    # see across chunks) to the base class's entity id, so `graph` collects them as
    # inbound edges instead of printing "(no relationships)" (S-R5 finding 29). A base
    # defined outside this repo (stdlib, imported) stays a name — the honest ceiling.
    name_to_id = {e.name: e.id for e in entities.values() if e.kind == "Class"}
    resolved, seen = [], set()
    for r in relationships:
        target = name_to_id.get(r.target, r.target) if r.type == "inherits" else r.target
        r = r if target == r.target else replace(r, target=target)
        if r.id not in seen:
            seen.add(r.id)
            resolved.append(r)
    return list(entities.values()), claims, resolved


def compile_registered_repos(repo_service):
    """Compile every enabled, on-disk registered repo (docs + code) into aggregated
    (entities, claims, relationships, repositories). The offline workspace compile that
    `praxis sync` and `praxis build` share — reuses the ADR-0005 per-repo compilers.

    The 4th element is a list of RepositorySource so the sealed manifest records what
    the brain was built from (surfaced by `praxis status` as "built from: ...")."""
    from praxis.contracts.brain_manifest_contract import RepositorySource
    entities: dict = {}
    claims: list = []
    relationships: list = []
    sources: list = []
    for r in repo_service.list_repositories():
        if not getattr(r, "enabled", True):
            continue
        path = Path(r.path)
        if not path.exists():
            continue
        sources.append(RepositorySource(id=r.name, source_commit=getattr(r, "commit", None) or ""))
        e, c = compile_repo_docs(path, r.name)
        for x in e:
            entities[x.id] = x
        claims += c
        e, c, rels = compile_repo_code(path, r.name)
        for x in e:
            entities[x.id] = x
        claims += c
        relationships += rels
    return list(entities.values()), claims, relationships, sources


# ── CLI commands (thin wrappers over the pure core) ─────────────────────────────

@app.command()
def draft(
    docs: Path = typer.Option(
        None, help="Repo whose own markdown docs to draft from (offline, no LLM). Defaults to the current directory."
    ),
    cache: Path = typer.Option(None, help="Cached threads dir to source claims from (spike/dev use)."),
    repo: str = typer.Option(None, help="Source label for the drafted skills (defaults to local/<dirname>)."),
) -> None:
    """Cluster surviving claims and draft one SKILL.md per topic into drafts/.

    Default (and `--docs <repo>`): the repo's own markdown (CONTRIBUTING/ADRs/
    README) via local_docs — the deterministic, third-party-LLM-free partner
    path (ADR-0005), mirroring `build --docs`. `--cache <dir>` sources claims
    from cached threads instead (spike/dev)."""
    if cache is not None:
        if not cache.exists():
            typer.echo(f"No cache at {cache}", err=True)
            raise typer.Exit(1)
        _, claims = compile_cached_threads(cache, repo or "cached/threads")
    else:
        src = docs or Path.cwd()
        if not src.exists():
            typer.echo(f"No repo at {src}", err=True)
            raise typer.Exit(1)
        source_repo = repo or f"local/{src.resolve().name}"
        _, claims = compile_repo_docs(src, source_repo)
    drafts = distill(claims)
    store = skills_store()
    names = write_drafts(drafts, store)
    typer.echo(f"Drafted {len(names)} skill(s) from {len(claims)} claims -> {_drafts_dir(store)}")
    for d in drafts:
        cited = sum(1 for s in d.steps if s.evidence_url)
        flag = "" if cited == len(d.steps) else f"  [{len(d.steps) - cited} UNCITED]"
        typer.echo(f"  {d.name}.md  ({len(d.steps)} steps, {cited} cited){flag}")

    # "Drafted 0 skill(s)" with no explanation sent people back to this same command in a
    # loop. Say which half failed — no claims to cluster, or claims too scattered.
    if not names:
        typer.echo("")
        if not claims:
            typer.echo("  No claims to cluster — nothing was compiled from that path.")
            typer.echo("  Check it holds prose docs (CONTRIBUTING / ADRs / README), then:")
            typer.echo("    praxis build --docs <path>   — compile them first")
        else:
            typer.echo(f"  {len(claims)} claim(s) found, but no topic had enough related")
            typer.echo("  claims to form a skill. Point --docs at docs that state rules")
            typer.echo("  (\"always…\", \"never…\", \"must…\") — ADRs and CONTRIBUTING work best.")


@app.command("list")
def list_cmd() -> None:
    """List draft and certified skills."""
    store = skills_store()
    listing = list_skills(store)
    typer.echo(f"store: {store}")
    typer.echo(f"drafts ({len(listing['drafts'])}):")
    for n in listing["drafts"]:
        typer.echo(f"  {n}")
    typer.echo(f"certified ({len(listing['certified'])}):")
    for n in listing["certified"]:
        typer.echo(f"  {n}")
        approval = _approval_of(_certified_dir(store), n)
        if approval:
            typer.echo(approval)

    # Guide the next step rather than leaving an empty listing dead-ended.
    if not listing["drafts"] and not listing["certified"]:
        typer.echo("")
        typer.echo("  No skills yet. Draft them from your compiled evidence:")
        typer.echo("    praxis skills draft --docs .    # cluster claims into draft skills")
        typer.echo("    praxis skills approve <name>    # you certify — named approver")
    elif listing["drafts"] and not listing["certified"]:
        typer.echo("")
        typer.echo(f"  Next: praxis skills approve {listing['drafts'][0]}")


def _load_identity(ctx: typer.Context) -> Optional[UserIdentity]:
    """The local approver profile (ADR-0007/0009), resolved the same way `whoami`
    does. None when no profile exists → approval is refused, never anonymous."""
    from surfaces.cli.services.identity_service import IdentityService
    from surfaces.cli.core.errors import IdentityNotFoundError

    data_dir = getattr(getattr(ctx.obj, "context", None), "workspace_dir", None)
    if data_dir is None:
        from surfaces.cli.core.paths import get_workspace_dir
        data_dir = get_workspace_dir()
    try:
        return IdentityService(data_dir).load()
    except IdentityNotFoundError:
        return None


@app.command()
def approve(
    ctx: typer.Context,
    name: str = typer.Argument(..., help="Draft filename to certify."),
    hardware_key: bool = typer.Option(
        False,
        "--hardware-key",
        help="Require a FIDO2 security-key touch and sign the certified bytes (ADR-0018).",
    ),
) -> None:
    """Promote a draft to certified. Refuses any \\[uncited] step, and stamps who
    approved it (ADR-0009) — approving with no `praxis login` profile fails loudly.

    With --hardware-key the approval is additionally signed by a registered
    security key (`praxis keys register`), so the approver's identity no longer
    rests on an editable local profile alone. Verify later with
    `praxis skills verify`."""
    signer = None
    if hardware_key:
        from surfaces.cli.services.hardware_key import NoAuthenticatorError, hardware_signer

        try:
            signer = hardware_signer(hardware_registry_path())
        except NoAuthenticatorError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(1)
        typer.echo("touch your security key to certify…")
    try:
        target = approve_skill(name, skills_store(), _load_identity(ctx), signer=signer)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1)
    typer.echo(f"certified -> {target}")


@app.command("verify")
def verify_cmd() -> None:
    """Check the hardware-key signature on every certified skill (ADR-0018).

    A skill with no signature is reported `unsigned` — legitimate under ADR-0009,
    not a failure. A signature that does not check out exits non-zero: the bytes
    changed after the approver touched their key."""
    from praxis.brain.hardware_signing import SignatureError, verify_signature

    store = skills_store()
    certified = _certified_dir(store)
    names = sorted(f.name for f in certified.glob("*.md")) if certified.exists() else []
    if not names:
        typer.echo("no certified skills to verify")
        return

    registry = hardware_registry_path()
    failures = 0
    for name in names:
        try:
            status, detail = verify_signature(
                (certified / name).read_text(encoding="utf-8"),
                registry=registry if registry.exists() else None,
            )
            typer.echo(f"  {status:8} {name}  — {detail}")
        except SignatureError as exc:
            failures += 1
            typer.echo(f"  INVALID  {name}  — {exc}", err=True)
    if failures:
        typer.echo(f"{failures} certified skill(s) failed signature verification", err=True)
        raise typer.Exit(1)
