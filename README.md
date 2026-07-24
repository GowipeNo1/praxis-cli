# Praxis CLI — Company Brain Runtime

> **Git stores source code.**  
> **GitHub stores collaboration.**  
> **LLMs generate answers.**  
> **Praxis compiles organizational intelligence.**  

```bash
pip install --force-reinstall --extra-index-url https://raw.githubusercontent.com/GowipeNo1/praxis-cli/main/dist/simple/ praxis-cli → praxis login → praxis init → praxis build → praxis connect
                                                                            ↓
                                                            Your AI now understands your company
```

Praxis compiles your repositories, architecture decision records (ADRs), ownership maps, and Git history into a deterministic, living **Company Brain** that Claude Code, Cursor, Codex, and Gemini query over MCP (Model Context Protocol).

---

## ⚡ 30-Second Quickstart

```bash
# 1. Install Praxis CLI (Private Partner Release)
pip install --force-reinstall --extra-index-url https://raw.githubusercontent.com/GowipeNo1/praxis-cli/main/dist/simple/ praxis-cli

# 2. Establish device identity (15 seconds, offline)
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
- [CLI Reference Guide](docs/CLI_REFERENCE.md) — Complete command index, options, flags, and examples.
- [Enterprise Distribution Guide](docs/ENTERPRISE_DISTRIBUTION.md) — Private PyPI release, hosting, and partner tokens.
- [System Architecture](docs/ARCHITECTURE.md) — Ontology primitives, compilation loop, MCP bridge, and 3-layer telemetry.
- [MCP Integration Guide](docs/MCP_INTEGRATION_GUIDE.md) — Step-by-step connection for Claude Code, Cursor, Codex, & Gemini.
- [Privacy & Security Boundary Policy](docs/PRIVACY_AND_SECURITY.md) — Zero-trust code boundary, POSIX permissions, and telemetry opt-out.
- [Benchmark Evaluation Protocol](benchmarks/README.md) — 100-query benchmark dataset, methodology, and latency metrics.

---

## 🛡️ Privacy & Data Boundary Model

Developers ask one question immediately: **"What leaves my machine?"**

| Data Category | Uploaded? | Storage & Protection Boundary |
| :--- | :---: | :--- |
| **Source Files** | ❌ **Never** | Remains local on developer device |
| **Raw Code** | ❌ **Never** | Local machine only |
| **Extracted Knowledge Graph** | ✅ **ONLY if user runs `praxis push`** | Private Organization Repository (`brain-<id>`) |
| **Credentials & Tokens** | ❌ **Never** | `~/.praxis/credentials.json` (POSIX `0600`) |
| **Anonymous Operational Telemetry** | ✅ **Optional** | Aggregated 3-layer counters (`praxis config set telemetry off`) |

---

## 💡 Essential CLI Commands

### 1. Visual Knowledge Graph (`praxis graph`)
Render an interactive ASCII visual knowledge graph directly in your terminal:
```bash
praxis graph auth
```
```text
Praxis Knowledge Graph — 'auth' Subsystem

  Authentication [Entity]
     │
     ├── OAuth Device Flow (RFC 8628) [Evidence: identity_service.py:44]
     │     └── ADR-021 (OAuth Device Authorization Architecture)
     │
     └── Profile Service [Dependency: profile_service.py:14]
           └── Enforces 0600 POSIX permissions

  Confidence: 98% · Owner: @platform-team
```

### 2. Deterministic Architecture Explanations (`praxis explain`)
Explain architectural decisions without running LLMs:
```bash
praxis explain auth
praxis explain architecture
```

### 3. Automated Hourly Background Sync (`praxis push --auto`)
Run background automated hourly push of the Company Brain artifact:
```bash
praxis push --auto
```

### 4. Self-Healing Diagnostics (`praxis doctor --fix`)
Diagnose and automatically repair missing dependencies, permissions, or MCP connections:
```bash
praxis doctor --fix
```

---

## 🔒 License

Proprietary Software. All Rights Reserved © Praxis Intelligence Inc.
