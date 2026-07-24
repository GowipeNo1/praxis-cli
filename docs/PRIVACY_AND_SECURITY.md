# Privacy & Security Boundary

Praxis is **local-first**. Compilation runs entirely on your machine, and your source
code never leaves it. This document states exactly what stays local, what leaves, and
when — grounded in the actual behavior of the CLI, not aspirational policy.

---

## 1. The core boundary: your code stays local

`praxis build` is **deterministic, offline, and uses no LLM** (ADR-0005). It scans the
repo, extracts an evidence-cited knowledge graph, folds certified skills, and seals a
Company Brain artifact — all on your disk. Raw source is never uploaded, and no
third-party service sees it.

The Company Brain that results is a **derivative**: evidence-cited claims and certified
skills with permalinks back to your source. It is not your source code.

---

## 2. What leaves your machine — and only when you ask

Nothing in the table below happens during `praxis build`. Each is triggered by an
explicit command or an explicit connector choice.

| Action | What is sent | Where | Trigger |
|---|---|---|---|
| `praxis update` | a version string request | the release index (`eldrion.in/dist`) | running `update`, or a periodic check |
| `praxis login` | your GitHub identity token, once | GitHub + the praxis gateway | running `login --remote` |
| `praxis push` / `pull` / `connect --remote` | the **sealed brain artifact** (claims + skills, *not* raw code) | your praxis gateway | explicit `push`/`pull`/remote connect |
| `praxis ask --connector openai\|gemini` | your question text | that LLM provider | choosing a third-party connector |
| thread connectors (e.g. GitHub) | API requests to the forge you named | that forge | ingesting threads you configured |

**Partner data rule (ADR-0006):** private partner data must run **deterministic-only or
local Ollama** — never a third-party LLM API. `praxis build` honors this by design (no
LLM at all); the third-party connectors under `ask` are an explicit, opt-in choice for
public/non-sensitive queries.

---

## 3. Telemetry is local-only

Telemetry is **stored on your machine and never transmitted.** It writes operational
counters to `~/.praxis/telemetry.json` — file/entity/claim counts, compile time, query
latency, and adoption-funnel flags. Per the service's own contract:

> No source code, no prompts, no file contents, no tokens ever collected.

There is no network transmission in the telemetry path — it is a local metrics file you
can read, keep, or delete.

Opt out entirely:

```bash
praxis config set telemetry off      # persistent, per-workspace
# or
export PRAXIS_TELEMETRY=0             # per-session / CI
```

---

## 4. Local storage

| Path | Contents |
|---|---|
| `<repo>/.praxis/config.toml` | workspace config (connector default, telemetry flag) |
| `~/.praxis/brain/` | the compiled Company Brain artifact |
| `~/.praxis/cloud.json` | gateway session token, written by `login` (only if you use the cloud) |
| `~/.praxis/telemetry.json` | local metrics (section 3) |

`PRAXIS_BRAIN_DIR` overrides the brain location. Credentials and tokens live only in
environment variables or these local files — never checked into a repo, never embedded
in the brain artifact.

---

## 5. The sealed-artifact guarantee

`praxis push` publishes the **sealed brain artifact** to the gateway — the intended step
for cloud serving and team sharing. The gateway serves it statelessly, runs no inference,
and never receives a raw repo. The boundary is that your **source** never leaves your
machine — not that the certified brain doesn't; publishing the brain is exactly how a team
serves the same certified skills to everyone. The seal (a content hash over the artifact)
is verified on load, so a served skill is provably the one that was certified. The gateway
is self-hostable for privacy-max deployments (in which case the brain stays on your own
infrastructure).

---

## 6. What this document does *not* claim

In the spirit of the project's honesty gate, this is an engineering description of
current behavior — not a legal or compliance certification. It makes no claim of GDPR,
SOC 2, HIPAA, or any formal certification, and no claim of encryption-at-rest beyond your
own filesystem's. Treat the boundary above as the accurate, verifiable one.
