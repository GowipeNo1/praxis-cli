# Praxis — Design Partner Handoff

Welcome. You've been invited to the Praxis private beta as a design partner. This one page
is your starting point; everything below links to the detail.

Praxis compiles your repositories, ADRs, ownership maps, and Git history into a
deterministic **Company Brain** — a cited, certified knowledge base your AI agents
(Claude Code, Cursor, Codex, Gemini) query over MCP. Not search, not a chatbot: every
answer is a verbatim, permalinked excerpt of your own source, and every executable skill
was approved by a named human on your team.

---

## 1. Access

Your invite email carries two things you need — keep them out of source control and chat:

- **Access code** — unlocks the CLI / Studio page at <https://eldrion.in/cli-studio>.
- **Private index access** — the CLI ships from a private PEP 503 index, not public PyPI.

The install command below only resolves with an approved invite.

## 2. Install (≈2 min)

```bash
pip install --force-reinstall --extra-index-url https://eldrion.in/dist/simple/ praxis-cli
praxis login    # GitHub Device Flow — opens github.com to authorize this device
```

`praxis doctor` runs deterministic health checks if anything looks off.

## 3. Your first 30 minutes

Follow **[DESIGN_PARTNER_KIT.md](DESIGN_PARTNER_KIT.md)** — install → certify a real rule
→ watch your agent execute it, cited to your source. It also lists the five things worth
evaluating and the three signals (TTFCS, token/context delta, executions/week) to measure.

## 4. What leaves your machine

`praxis build` is **local and deterministic — your source never touches the cloud.**
`praxis push` then publishes only the **sealed brain artifact** (certified skills + cited
claims, not source) to your gateway so your team serves the same skills. Full detail:
**[PRIVACY_AND_SECURITY.md](PRIVACY_AND_SECURITY.md)**.

## 5. Reference

| Doc | What it covers |
|---|---|
| [DESIGN_PARTNER_KIT.md](DESIGN_PARTNER_KIT.md) | The 30-minute install→certify→prove flow |
| [PRIVACY_AND_SECURITY.md](PRIVACY_AND_SECURITY.md) | What is / isn't sent, and the seal |
| [ENTERPRISE_DISTRIBUTION.md](ENTERPRISE_DISTRIBUTION.md) | Self-hosting the gateway, private index |
| [antigravity-mcp.md](antigravity-mcp.md) | Wiring the brain into your MCP client |

## 6. Support

Reply to your invite for direct founder support — a walkthrough, scoping a pilot, or
help reading your numbers. Bring the measurements from the kit; real numbers on your own
repo are the most useful feedback we can act on.
