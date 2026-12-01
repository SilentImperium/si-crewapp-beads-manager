"""The app's local ledger: GitHub issue URL -> bead, plus lease, sync, approval
and PR state. Lives at ``<app data dir>/ledger.json``.

This is the app's own view *on top of* the Beads store. It is what makes intake
idempotent (an issue never maps to two beads) and lets claim leases, the
human-approval leg of the gate and the PR/test evidence survive a gateway
restart.

Add-only + atomic: writes go to a temp file then replace, under a lock, exactly
like the companion's registry.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from typing import Any

from ._host import app_data_dir

_lock = threading.Lock()

SCHEMA = "si-crewapp-beads-manager/ledger@1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def path() -> Any:
    return app_data_dir() / "ledger.json"


def load() -> list[dict[str, Any]]:
    """Every ledger entry. A missing or corrupt file is ``[]``."""
    p = path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = data.get("entries") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        return []
    return [e for e in entries if isinstance(e, dict)]


def by_bead(bid: str) -> dict[str, Any] | None:
    for e in load():
        if str(e.get("bead_id") or "") == str(bid):
            return e
    return None


def find_by_issue(issue_url: str) -> dict[str, Any] | None:
    """The ledger entry for a GitHub issue URL, if one exists (idempotency key)."""
    want = str(issue_url or "").strip()
    if not want:
        return None
    for e in load():
        if str(e.get("issue_url") or "").strip() == want:
            return e
    return None


def upsert(entry: dict[str, Any]) -> dict[str, Any]:
    """Add *entry* keyed by issue_url (or bead_id); refresh volatile fields if known.

    Add-only: a known issue is never removed. Returns the entry as stored.
    """
    key = str(entry.get("issue_url") or entry.get("bead_id") or "").strip()
    with _lock:
        entries = load()
        stored: dict[str, Any] | None = None
        for i, existing in enumerate(entries):
            ek = str(existing.get("issue_url") or existing.get("bead_id") or "").strip()
            if ek and ek == key:
                stored = existing
                entries[i] = stored
                break
        if stored is None:
            stored = {"created": _now(), **entry}
            entries.append(stored)
        else:
            for k, v in entry.items():
                if v is not None:
                    stored[k] = v
        _write(entries)
    return stored


def record_claim(bid: str, owner: str, seconds: int) -> dict[str, Any]:
    """Set/refresh a claim lease on a bead's ledger entry."""
    return _mutate(bid, lambda e: _set_lease(e, owner, seconds))


def extend_claim(bid: str, owner: str, seconds: int) -> dict[str, Any]:
    return record_claim(bid, owner, seconds)


def release(bid: str) -> dict[str, Any]:
    return _mutate(bid, lambda e: _clear_lease(e))


def set_approval(bid: str, approved: bool) -> dict[str, Any]:
    return _mutate(bid, lambda e: e.update({"human_approval": bool(approved), "updated": _now()}))


def set_pr(bid: str, pr_url: str) -> dict[str, Any]:
    return _mutate(bid, lambda e: e.update({"pr_url": pr_url, "updated": _now()}))


def mark_sync(ts: str | None = None) -> None:
    with _lock:
        entries = load()
        stamp = ts or _now()
        for e in entries:
            e["last_sync"] = stamp
        if entries:
            _write(entries)


def lapsed() -> list[str]:
    """Bead ids whose claim lease has expired (ready to be re-queued)."""
    now = datetime.now(timezone.utc)
    out: list[str] = []
    for e in load():
        lease = e.get("lease")
        if not lease:
            continue
        try:
            exp = datetime.fromisoformat(lease["expires"])
        except (KeyError, ValueError, TypeError):
            continue
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            out.append(str(e.get("bead_id") or ""))
    return out


# ---------------------------------------------------------------------------
# internals

def _set_lease(e: dict[str, Any], owner: str, seconds: int) -> None:
    e["lease"] = {
        "owner": owner,
        "expires": (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(),
    }
    e["status"] = "claimed"
    e["updated"] = _now()


def _clear_lease(e: dict[str, Any]) -> None:
    e["lease"] = None
    if e.get("status") == "claimed":
        e["status"] = "open"
    e["updated"] = _now()


def _mutate(bid: str, fn: Any) -> dict[str, Any]:
    want = str(bid)
    with _lock:
        entries = load()
        for e in entries:
            if str(e.get("bead_id") or "") == want:
                fn(e)
                _write(entries)
                return e
        # no entry yet: create a minimal one so claims/approvals always have a home
        e = {"bead_id": want, "status": "open", "created": _now()}
        fn(e)
        entries.append(e)
        _write(entries)
        return e


def _write(entries: list[dict[str, Any]]) -> None:
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"schema": SCHEMA, "entries": entries}, indent=2), encoding="utf-8")
    tmp.replace(p)
