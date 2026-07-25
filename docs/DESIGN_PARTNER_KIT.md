# Design Partner Onboarding Kit

A 30-minute, self-guided path from install to your AI agent executing a rule **you**
certified, citing **your** source. praxis-cli is in private beta — this assumes you have
an approved invite. Product page: [eldrion.in/cli-studio](https://eldrion.in/cli-studio).

Your code never leaves your machine during any of this (`praxis build` is deterministic
and offline — see [Privacy & Security](PRIVACY_AND_SECURITY.md)).

---

## The 30-minute flow

```bash
# 1. Install (≈2 min) — private index, needs your invite
pip install --extra-index-url https://eldrion.in/dist/simple/ praxis-cli

# 2. Identity (GitHub Device Flow — prints a github.com URL + device code to enter;
#    it does not open a browser for you)
praxis login

# 3. Set up the workspace in your repo
cd <your-repo> && praxis init

# 4. Compile your Company Brain (deterministic, local, no LLM)
praxis build            # or: praxis build --docs .   to compile this repo's ADRs / docs
                        #     add --code . for the architecture graph from its source

# 5. Draft, review & certify — YOU are the named approver
praxis skills draft --docs .   # cluster the compiled claims into draft skills
praxis skills                  # list them — every step cited to a real file+line
praxis skills approve <skill>  # certify it; your name is on it
praxis build                   # re-seal, now with the certified skill inside

# 6. Publish to your cloud — required; this is how Praxis serves your brain
#    Uploads the SEALED brain — certified skills + cited claims, NOT your source — to
#    your gateway, so teammates serve the same certified skills over MCP. The FIRST push
#    also installs a git pre-push hook, so from here on every `git push` automatically
#    rebuilds and re-syncs the brain — no manual step.
praxis push

# 7. Wire it into your tools
praxis connect          # local stdio — but once you have run `login --remote`, plain
                        # `connect` uses that gateway. `connect --remote <url>` is explicit.

# 8. Prove it end-to-end
#    Ask your AI a question the certified rule answers — the answer comes back
#    cited to your source, and the skill-read counter fires.
```

If a step fails, `praxis doctor` runs deterministic health checks and points at the fix.

---

## Five things worth evaluating

These are suggested lenses for judging whether Praxis earns a place in your stack — not a
scored rubric:

1. **Fidelity** — pick a real rule your team follows. Does the certified skill state it
   correctly, and is every claim cited to an actual file/line permalink you can open?
2. **Certification** — did *you* approve it (not the tool)? Is the accountability trail
   — who certified what, and from which evidence — clear?
3. **Coverage** — of your top pain points (onboarding questions, tribal knowledge,
   "why is it done this way"), how many does a compiled brain actually answer?
4. **Token/context delta** — on one real task, run your agent with and without the brain
   connected. Compare the IDE-reported token usage (see below).
5. **Fit** — does it slot into your existing IDE/agent workflow via `connect`, or does it
   demand you change how you work?

---

## What to measure

Three real signals, all producible in one session:

- **TTFCS** — time to first certified skill: wall-clock from a cold `praxis build` to
  your first approved, cited skill. Time it yourself: `build --docs`/`--code` prints its
  own compile elapsed (`built in 0.5s`) and plain `praxis build` prints no timing at all,
  so neither is the end-to-end TTFCS.
- **Token / context delta** — the same real task in your IDE, with vs without the brain
  connected. Record the IDE-reported token counts and publish whatever they say.
- **Executions/week** — the skill-read counter increments each time your agent pulls a
  certified skill over MCP (recorded locally).

Report the numbers you actually see. Praxis's value stands or falls on real measurements,
not projected ones.

---

## Data & consent

- **Publishing is required — it's how Praxis works.** `build` is local and deterministic
  (your **source never touches the cloud**); `praxis push` then publishes the **sealed brain
  artifact** (certified skills + cited claims, not source) to your gateway so your team
  serves it. The first push installs a git pre-push hook, so every subsequent `git push`
  keeps the brain in sync automatically — no manual step. (Telemetry is a few local-only
  counters — builds, skill reads — written to `~/.praxis/telemetry.json` and never
  transmitted; opt out with `praxis config set telemetry off` or `PRAXIS_TELEMETRY=0`.)
- For a demo recording, you choose what to capture — offer to record against a stand-in
  repo and keep your real brain for private metrics.

---

## Support

Use the contact on your invite for direct founder support — questions, a walkthrough, or
scoping a pilot. Bring the numbers from "What to measure"; that's the most useful feedback
we can act on.
