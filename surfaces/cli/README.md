# Praxis CLI

The command line interface for **Praxis**, the Organizational Intelligence Platform.

## Installation
Currently, the CLI can be executed locally in development mode:
```bash
python -m surfaces.cli.main
```

## Available Commands
- `praxis`: Prints the ASCII art welcome banner.
- `praxis version`: Displays version info for Praxis CLI, Python, OS platform, and active workspace paths.
- `praxis doctor`: Conducts system diagnostics (Python version, sqlite3, git, write access, configuration health).
- `praxis config`: Manages configuration properties in `~/.praxis/config.json`.
  - `config list`
  - `config get [key]`
  - `config set [key] [val]`
- `praxis update`: Simulates update check progress bars.

## Architectural Layers
The CLI follows a strict **Clean Architecture** model:
1. **Commands (Thin CLI Adapters)**: `surfaces/cli/commands/` - maps commands to Typer functions, handles input flags. No business logic.
2. **Services (Application Logic)**: `surfaces/cli/services/` - contains core business rules and diagnostics.
3. **Models (Shared Data Structures)**: `surfaces/cli/models/` - pure dataclasses modeling configuration schema and diagnostic checks.
4. **Core (Infrastructure)**: `surfaces/cli/core/` - loader logic for SQLite/JSON, Console UI formatting, error handlers, paths, and registry.
