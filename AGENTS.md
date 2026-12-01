# SI Beads Manager — product context

The durable, **cross-repository machine work ledger** for the Silent Imperium
Kiro Crew fleet. It is the Beads layer of the "Kiro Crew + Issue Radar + Beads"
operating model: Issue Radar is intake, **this app is the machine ledger**, and
Crew's native memory stays the knowledge/preference store.

## Role (locked)

- **Ledger + dispatch only.** It manages work state (beads, ready frontier,
  claim leases, the completion gate) and *signals* work. It does **not** run
  coding agents - Crew / Issue Radar workers or a local agent harness do that and
  call back with heartbeat/complete.
- **Single cross-repo store.** One Dolt-backed factory-ledger store spans all
  products, so work-attached learnings (decisions, rejected approaches, lessons)
  are visible across every product.

## Boundaries (do-not list)

- Do NOT store knowledge / preferences / standing lessons here - that is Crew
  memory. Beads carry *work-attached* learnings only.
- Do NOT manage GitHub issue discussion. (Opt-in: post a PR URL back to the issue.)
- Do NOT recreate semantic memory. The optional `learn.distill` bridge is a
  one-way hand-off, not a knowledge store.

## The hard completion gate (locked)

A bead closes **only** when all three hold: ① linked PR **merged**, ② **CI
green** (GitHub check status), ③ **human approval** (recorded in the ledger).
Unverifiable legs (no token / no network) are surfaced as blockers, never
silently passed.

## Phase 0 prerequisites (host, not the app)

1. Install the Beads CLI (`bd`) + Dolt.
2. Start a Dolt **server** (server mode = multi-writer; embedded is single-writer).
3. Create the single cross-repo factory-ledger store (git + Dolt) with a `.beads/` store.
4. Confirm the `bd` subcommands/flags against your installed version - they are
   isolated in `backend/beads.py::_cmd_*`.

Until then the app runs in **dry-run** (a local JSON stub) or read-only, and the
UI says so. `bd`/Dolt are not required for the app to load.

## Golden commands

- `python -m compileall backend` - syntax-check the backend.
- Run the gateway with the app enabled; open `/apps/si-crewapp-beads-manager`.
- Set `dry_run: true` (Settings) to exercise the full loop without the toolchain.

## Shape

- `app.json` - manifest (hooks, ui, permissions)
- `backend/` - Python: `app_hooks.py`, `routes.py`, `_host.py`, `beads.py`
  (bd/Dolt adapter + stub), `ledger.py` (issue↔bead map + leases), `radar.py`
  (in-process Issue Radar), `claims.py` (leases/heartbeats), `gates.py` (hard
  gate), `github.py` (PR/CI reads), `learn.py` (learnings + distill),
  `config.py` (settings)
- `ui/` - `index.mjs` + `lib.mjs` dashboard

Registered in `../si-kirocrew-app-registry/app-registry.json`.
