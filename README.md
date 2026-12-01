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

## Phase 0 — Toolchain setup

The app loads and runs in dry-run without any of this. To get real beads:

### 1. Install Dolt

<details>
<summary><b>macOS / Linux</b></summary>

```bash
# macOS
brew install dolt

# Linux (Debian/Ubuntu)
curl -s https://repo.dolthub.com/install.sh | bash
```

</details>

<details>
<summary><b>Windows</b></summary>

```powershell
# Download from: https://github.com/dolthub/dolt/releases
# or via winget (if available)
winget install Dolt.Dolt
```

</details>

Docs: [dolthub.com/docs/start/dolt/quickstart](https://docs.dolthub.com/docs/start/dolt/quickstart)

### 2. Install the Beads CLI (`bd`)

<details>
<summary><b>macOS / Linux</b></summary>

```bash
# Homebrew (recommended)
brew install beads

# or one-line install script
curl -fsSL raw.githubusercontent.com/gastownhall/beads/main/scripts/install.sh | bash

# or npm
npm install -g @beads/bd
```

</details>

<details>
<summary><b>Windows</b></summary>

```powershell
# npm (recommended — installs a bd.cmd shim)
npm install -g @beads/bd

# or download a prebuilt binary from:
# https://github.com/gastownhall/beads/releases
# and add to %PATH%
```

> **Note:** When installed via npm on Windows, `bd` is a `.cmd` shim.
> Node's `execFile`/`spawn` need `shell: true` to run it.

</details>

Verify: `bd version`

Docs: [beads.gascity.com](https://beads.gascity.com/) · [github.com/gastownhall/beads](https://github.com/gastownhall/beads)

### 3. Start a Dolt server

<details>
<summary><b>macOS / Linux</b></summary>

```bash
# Server mode (multi-writer)
dolt sql -server --port 3306

# or
dolt start --port 3306
```

</details>

<details>
<summary><b>Windows</b></summary>

```powershell
# Server mode (multi-writer)
dolt sql -server --port 3306

# or
dolt start --port 3306
```

</details>

> Server mode supports multiple concurrent writers. Embedded mode is single-writer only.

### 4. Create the factory-ledger store

```bash
mkdir si-factory-ledger && cd si-factory-ledger
git init
bd init          # creates .beads/ store
```

### 5. Confirm `bd` flags

Subcommands/flags are isolated in [`backend/beads.py`](backend/beads.py) (`_cmd_*` functions).
If your `bd` version differs, only that file needs updating.

### 6. Configure the app

Settings tab in the UI, or `backend/config.py`:

| Key | Purpose |
|---|---|
| `dolt_url` | Dolt server connection string |
| `store_path` | Path to the factory-ledger store |
| `github_token` | For PR/CI reads (masked in UI) |
| `dry_run` | `true` = exercise the full loop without the toolchain |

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

# Enable dry_run in Settings to exercise the full loop
# without bd/Dolt installed.
```

## Boundaries

- **Ledger + dispatch only.** Signals work; does not run coding agents.
- **No knowledge store.** Work-attached learnings only; standing lessons live in Crew memory.
- **No issue discussion.** Opt-in: post a PR URL back to the issue.
