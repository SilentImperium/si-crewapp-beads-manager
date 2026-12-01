"""Claim leases + heartbeats: atomic claim of the next ready bead, lease
extension, and lapsed-lease release so no worker double-holds a bead.

This is the "dispatch only" surface from the design: the app hands a worker the
task payload for a claimed bead and tracks the lease; the actual coding is done
by Crew / Issue Radar workers or a local agent harness, which call back with
:func:`heartbeat` (still alive) and, eventually, the completion route.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from . import beads, config, ledger


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lease_expires(seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def _task(bead: dict[str, Any]) -> dict[str, Any]:
    """The dispatch payload a worker uses to do the work on a claimed bead."""
    repo = str(bead.get("repo") or "")
    return {
        "bead_id": bead.get("id"),
        "title": bead.get("title"),
        "repo": repo,
        "product": bead.get("product"),
        "issue_url": bead.get("issue_url"),
        "priority": bead.get("priority"),
        "deps": bead.get("deps", []),
        "pr_target": repo,
        "instructions": (
            "Implement the fix for the linked issue and open a pull request; do not "
            "merge. Record the PR URL and test evidence on the bead, then request "
            "human review."
        ),
    }


def claim_next(owner: str = "", seconds: int | None = None) -> dict[str, Any]:
    """Atomically claim the next ready bead and return its task payload.

    Returns ``{ok: True, empty: True}`` when the ready frontier is empty.
    """
    sec = seconds or int(config.load().get("lease_seconds", 900))
    bead = beads.claim(owner)
    if bead is None:
        return {"ok": True, "empty": True}
    bid = str(bead.get("id") or "")
    ledger.record_claim(bid, owner, sec)
    if bead.get("issue_url"):
        ledger.upsert(
            {
                "bead_id": bid,
                "issue_url": bead["issue_url"],
                "repo": bead.get("repo"),
                "product": bead.get("product"),
                "status": "claimed",
            }
        )
    return {
        "ok": True,
        "empty": False,
        "bead": bead,
        "task": _task(bead),
        "lease_expires": _lease_expires(sec),
    }


def heartbeat(bid: str, owner: str = "", seconds: int | None = None) -> dict[str, Any]:
    """Extend a bead's claim lease while a worker is still alive."""
    sec = seconds or int(config.load().get("lease_seconds", 900))
    ledger.record_claim(bid, owner, sec)
    try:
        beads.update(bid, status="claimed")
    except beads.BeadsError:
        pass
    return {"ok": True, "bead_id": bid, "lease_expires": _lease_expires(sec)}


def release(bid: str) -> dict[str, Any]:
    """Release a claim, making the bead ready again for another worker."""
    ledger.release(bid)
    try:
        beads.update(bid, status="open")
    except beads.BeadsError:
        pass
    return {"ok": True, "bead_id": bid}


def reap() -> dict[str, Any]:
    """Release every lapsed lease so its bead re-enters the ready frontier."""
    lapsed = ledger.lapsed()
    for bid in lapsed:
        if bid:
            release(bid)
    return {"ok": True, "released": lapsed, "count": len(lapsed)}
