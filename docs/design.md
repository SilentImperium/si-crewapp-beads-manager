# Design note — SI Beads Manager

One page. The decisions live in `AGENTS.md`; this is the "why and how it fits".

## Position in the operating model

```
GitHub Issues  ->  human commitments / discussion
Issue Radar    ->  intake + monitoring (watch loop, crews)
SI Beads Mgr   ->  machine execution ledger (this app): beads, ready frontier,
                   claim leases, the hard completion gate, cross-product learnings
Crew memory    ->  knowledge / preferences / standing lessons
Git            ->  code + implementation history
```

This app owns **explicit, durable, dependency-aware work state**. It is the
piece Crew does not model as strongly, and it is deliberately *not* a semantic
memory system.

## Data model

- **Bead** (in the single Beads/Dolt store, cross-repo): `id`, `title`,
  `product`, `repo`, `issue_url` (external ref), `status` (open/claimed/done),
  `priority`, `deps[]`, `claim{owner,expires}`, `pr_url`, `test_evidence`,
  `human_approval`, `decisions[]`, `rejected_approaches[]`, `lesson`, `dolt_rev`.
- **App-local ledger** (`ledger.json`): `issue_url -> bead_id` map, active
  leases, last-sync, PR + approval state. This is what makes intake idempotent
  and lets leases/approval survive a gateway restart.

## The four shipped pieces

1. **Ledger core + UI** - `beads.py` (thin `bd` wrapper + stub), `ledger.py`,
   dashboard (frontier, sync, create/link).
2. **Issue Radar auto-intake** - `radar.py` (in-process, best-effort) -> a bead
   with the issue URL as external ref; idempotent + Radar-off-tolerant. Manual
   creation always works as the fallback.
3. **Claim leases + heartbeats** - `claims.py`: `bd ready --claim` -> lease;
   heartbeat extends; lapse re-queues so no worker double-holds.
4. **Completion gate + evidence** - `gates.py` hard gate (merged + CI green +
   human approval); `github.py` reads PR/CI state best-effort; close -> `bd done`
   + Dolt push.

## Graceful degradation

- `bd`/Dolt absent **or** `dry_run` on -> a local JSON stub keeps the whole loop
  runnable and testable; beads are flagged `dolt_rev: "stub"`.
- Issue Radar off -> intake degrades to manual bead creation.
- No GitHub token / no network -> gate legs report `known: false` (unverifiable),
  never a hard pass.

## Open / Phase 5

- Confirm `bd` flags in `beads.py::_cmd_*` against the installed CLI.
- Wire `learn.distill` to the real Crew shared-memory API (currently records
  intent only).
- Optional: per-label gate overrides (e.g. auto-close low-risk labels).
