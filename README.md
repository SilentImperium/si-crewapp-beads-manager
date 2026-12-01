# SI Beads Manager

Durable, cross-repository **machine work ledger** for the Silent Imperium Kiro Crew fleet.
Part of the "Kiro Crew + Issue Radar + Beads" operating model:

```
GitHub Issues  →  human commitments / discussion
Issue Radar    →  intake + monitoring
SI Beads Mgr   →  machine execution ledger (this app)
Crew memory    →  knowledge / preferences
```

## What it does

- Manages **beads** (work items) with dependency-aware ready frontiers
- **Claim leases** with heartbeats so no worker double-holds
- **Hard completion gate**: a bead closes only when ① linked PR merged, ② CI green, ③ human approval recorded
- **Cross-product learnings**: decisions, rejected approaches, and lessons attached to work
- **Issue Radar intake**: auto-creates beads from eligible issues (idempotent, Radar-off-tolerant)
- Degrades gracefully: runs in **dry-run** (local JSON stub) when `bd`/Dolt are absent

## Phase 0 — Toolchain setup (host)

The app loads and runs in dry-run without any of this. To get real beads:

1. **Install the Beads CLI** (`bd`) and **Dolt**.
   ```bash
   # Dolt
   brew install dolt          # macOS
   # or: https://docs.dolthub.com/docs/start/dolt/quickstart

   # Beads CLI
   # (see the Beads project for your platform's install method)
   ```

2. **Start a Dolt server** (server mode = multi-writer; embedded is single-writer).
   ```bash
   dolt sql -server
   # or: dolt start --port 3306
   ```

3. **Create the single cross-repo factory-ledger store** (git + Dolt) with a `.beads/` store.
   ```bash
   mkdir si-factory-ledger && cd si-factory-ledger
   git init
   bd init          # creates .beads/ store
   ```

4. **Confirm `bd` subcommands/flags** against your installed version — they are isolated in
   `backend/beads.py::_cmd_*` so only that file needs updating if flags change.

5. **Configure the app** (Settings tab in the UI, or `config.py`):
   - `dolt_url` — Dolt server connection string
   - `store_path` — path to the factory-ledger store
   - `github_token` — for PR/CI reads (masked in UI)
   - `dry_run: true` — exercise the full loop without the toolchain

## Repository layout

```
app.json          manifest (hooks, ui, permissions)
backend/          Python: app_hooks.py, routes.py, beads.py, ledger.py,
                  radar.py, claims.py, gates.py, github.py, learn.py, config.py
ui/               index.mjs + lib.mjs dashboard (no build step)
docs/             design notes
```

Registered in `../si-kirocrew-app-registry/app-registry.json`.

## Quick start (dry-run)

```bash
# Syntax-check the backend
python -m compileall backend

# Run the gateway with the app enabled, then open:
#   /apps/si-crewapp-beads-manager

# Enable dry-run in Settings to exercise the full loop
# without bd/Dolt installed.
```

## Boundaries

- **Ledger + dispatch only.** Signals work; does not run coding agents.
- **No knowledge store.** Work-attached learnings only; standing lessons live in Crew memory.
- **No issue discussion.** Opt-in: post a PR URL back to the issue.
