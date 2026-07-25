# Praxis CLI — Company Brain Runtime

> **Git stores source code.**  
> **GitHub stores collaboration.**  
> **LLMs generate answers.**  
> **Praxis compiles organizational intelligence.**  

```text
pip install --force-reinstall --extra-index-url https://eldrion.in/dist/simple/ praxis-cli → praxis login → praxis init → praxis build → praxis connect
                                                                            ↓
                                                            Your AI now understands your company
```

Praxis compiles your repositories, architecture decision records (ADRs), ownership maps, and Git history into a deterministic, living **Company Brain** that Claude Code, Cursor, Codex, and Gemini query over MCP (Model Context Protocol).

---

## ⚡ 30-Second Quickstart

```bash
# 1. Install Praxis CLI (Private Partner Release)
pip install --force-reinstall --extra-index-url https://eldrion.in/dist/simple/ praxis-cli

# 2. Establish device identity (GitHub Device Flow — prints a github.com URL and a
#    device code for you to open and enter; no browser is launched for you)
praxis login

# 3. Initialize your workspace
praxis init

# 4. Compile your Company Brain
praxis build

# 5. Connect AI IDE tools (Claude Code, Cursor, Codex, Gemini)
praxis connect
```

After running `praxis connect`, open Claude Code or Cursor — your AI agent will automatically query the Company Brain with 100% cited evidence!

---

## 🚀 Design Partner Onboarding Package

Are you a Design Partner onboarding an engineering team? Check out our complete self-guided onboarding package:
- 📦 **[Design Partner Onboarding Kit](docs/DESIGN_PARTNER_KIT.md)** — 30-minute self-guided checklist, 5 recommended questions, demo walkthrough, and direct founder support.

---

## 📖 Complete Documentation Index

- [Design Partner Kit](docs/DESIGN_PARTNER_KIT.md) — 30-minute onboarding checklist, 5 recommended questions, feedback form.
- [Enterprise Distribution Guide](docs/ENTERPRISE_DISTRIBUTION.md) — Private PyPI release, hosting, and partner tokens.
- [Antigravity / MCP Integration](docs/antigravity-mcp.md) — Connecting your AI IDE to the Company Brain over MCP.
- [Privacy & Security Boundary Policy](docs/PRIVACY_AND_SECURITY.md) — what stays local, what leaves and when, and every file Praxis writes on your disk.

---

## 🛡️ Privacy & Data Boundary Model

Developers ask one question immediately: **"What leaves my machine?"**

| Data Category | Uploaded? | Storage & Protection Boundary |
| :--- | :---: | :--- |
| **Source Files** | ❌ **Never** | Remains local on developer device |
| **Raw Code** | ❌ **Never** | Local machine only |
| **Extracted Knowledge Graph** | ✅ **ONLY if user runs `praxis push`** | Your Praxis gateway — the sealed brain artifact, uploaded over HTTPS |
| **Credentials & Tokens** | ❌ **Never** | `~/.praxis/workspace/credentials.json` (POSIX `0600` where the OS supports it) |
| **Operational Telemetry** | ❌ **Never** | None is collected today — no counter is recorded and nothing is transmitted |

---

## 💡 Essential CLI Commands

### 1. Knowledge Graph (`praxis graph`)
Render the compiled entities and their relationships for a topic directly in your terminal. Everything shown is read from your sealed brain — nothing is synthesized:
```bash
praxis graph auth
```
```text
Praxis Knowledge Graph — 'auth'

  AuthService [Class]  src/auth.py
     └── inherits → BaseService
```

Architecture edges come from compiled **source**, so include it when you build
(`praxis build --docs . --code .`); a docs-only brain has claims but no edges, and
`graph` says so rather than inventing any.

### 2. Deterministic Explanations (`praxis explain`)
Explain a compiled topic — components and evidence-backed claims — without running any LLM. Pass any entity or topic your brain contains; unknown topics report "no evidence" rather than inventing an answer:
```bash
praxis explain auth
```

### 3. Automatic Sync on Git Push (`praxis push`)
The first `praxis push` installs a fail-open git pre-push hook, so every subsequent `git push` rebuilds and pushes your Company Brain automatically — no extra step. The hook lives in `.git/hooks`, so it is per-clone: each developer gets it by running `praxis push` once themselves.
```bash
praxis push
```

### 4. Self-Healing Diagnostics (`praxis doctor --fix`)
Run seven deterministic health checks. `--fix` repairs the three that are safely
automatable — an uninitialized workspace config, a missing data directory, and a
detected-but-unconfigured MCP connection — and prints the remediation for the rest:
```bash
praxis doctor --fix
```

---

## 🔗 Links

- **Product page** — [eldrion.in/cli-studio](https://eldrion.in/cli-studio)
- **Eldrion** — [eldrion.in](https://eldrion.in)
- **Design-partner handoff** — [docs/PARTNER_HANDOFF.md](docs/PARTNER_HANDOFF.md)
- **Onboarding kit** — [docs/DESIGN_PARTNER_KIT.md](docs/DESIGN_PARTNER_KIT.md)
- **Privacy & security** — [docs/PRIVACY_AND_SECURITY.md](docs/PRIVACY_AND_SECURITY.md)

---

## 🔒 License

Proprietary Software. All Rights Reserved © Praxis Intelligence Inc.
