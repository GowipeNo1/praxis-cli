# Connecting Praxis to Antigravity (manual fallback)

`praxis connect` writes the MCP entry automatically. This doc is the fallback if
your Antigravity build uses a different config path, or you prefer to wire it by hand.

## What Praxis registers

A stdio MCP server named `praxis-company-brain`:

```json
{
  "mcpServers": {
    "praxis-company-brain": {
      "command": "praxis",
      "args": ["mcp"]
    }
  }
}
```

If `praxis` is not on your PATH, use the absolute path to the executable, e.g.
`"command": "C:\\Users\\<you>\\.venv\\Scripts\\praxis.exe"` (doubled backslashes in JSON).

## Config file location (version-split)

- **Antigravity 2.x (current):** `~/.gemini/config/mcp_config.json`
  (`%USERPROFILE%\.gemini\config\mcp_config.json` on Windows)
- **Launch-era builds:** `~/.gemini/antigravity/mcp_config.json`
- **Per-workspace override:** `.agents/mcp_config.json` in the workspace root (wins over global)

To confirm which your build reads: in Antigravity, open the Agent panel →
`...` menu → **MCP Servers** → **Manage MCP Servers** → **View raw config** — that
button opens the exact file in use.

## After editing

Click the refresh button in Manage MCP Servers (or reload the window). The status
dot may lag even when the tools already work.

## Verify

Ask the agent to call the `skills` tool — it should list
`implement-autoformat-capabilities.md` (or your team's certified skills) with
clickable source permalinks.
