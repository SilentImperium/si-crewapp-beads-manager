"""Beads/Dolt adapter: one thin, centralized wrapper over the ``bd`` CLI.

This app is the machine execution ledger. Every Beads operation goes through
here so the fast-evolving ``bd`` flags live in exactly one place. Two backends:

* **real** - shells out to the ``bd`` CLI + a Dolt server (the Phase 0
  toolchain). The exact subcommands/flags in :func:`_cmd` are the ones to confirm
  against the installed CLI; they are isolated here for that reason.
* **stub** - when ``bd`` is absent *or* ``dry_run`` is on, a local JSON store keeps
  the whole loop (create / ready / claim / update / close) runnable and testable.
  Stub beads are flagged ``dolt_rev: "stub"`` so a UI can show they are not synced.

Public ops never import ``kiro_crew`` and raise :class:`BeadsError` on failure.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from datetime import datetime, timedelta, timezone
from typing import Any

from . import config

BD_BIN_ENV = "SI_BD_BIN"


class BeadsError(RuntimeError):
    """A Beads operation failed."""


class ToolchainUnavailable(BeadsError):
    """The real toolchain (``bd``) is not present and dry_run is off."""


def _bd() -> str:
    return os.environ.get(BD_BIN_ENV, "bd")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# toolchain probe

def probe() -> dict[str, Any]:
    """Report toolchain readiness without mutating anything.

    ``ready`` is true when the loop can operate - either the real ``bd`` is on the
    PATH or a dry-run stub is in play.
    """
    cfg = config.load()
    bd = shutil.which(_bd())
    dolt = shutil.which("dolt")
    dry = bool(cfg.get("dry_run"))
    ready = dry or bool(bd)
    reason = ""
    if not bd and not dry:
        reason = f"`{_bd()}` CLI not found on PATH (install Beads, or enable dry_run)"
    return {
        "bd": bool(bd),
        "dolt": bool(dolt),
        "dry_run": dry,
        "ready": ready,
        "store_path": cfg.get("store_path", ""),
        "dolt_url": cfg.get("dolt_url", ""),
        "reason": reason,
    }


def _using_stub() -> bool:
    return bool(config.load().get("dry_run")) or not shutil.which(_bd())


# ---------------------------------------------------------------------------
# stub backend (local JSON store)

_stub_lock = threading.Lock()
_next_seq = [1]


def _stub_path() -> Any:
    from ._host import app_data_dir

    return app_data_dir() / "beads-stub.json"


def _stub_load() -> list[dict[str, Any]]:
    p = _stub_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data.get("beads", [])
    except (OSError, ValueError):
        pass
    return []


def _stub_save(beads: list[dict[str, Any]]) -> None:
    p = _stub_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"beads": beads}, indent=2), encoding="utf-8")
    tmp.replace(p)


def _stub_ready(beads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    done = {b["id"] for b in beads if b.get("status") == "done"}
    out = []
    for b in beads:
        if b.get("status") not in ("open", "claimed"):
            continue
        deps = [d for d in b.get("deps", []) if d not in done]
        if not deps and b.get("status") == "open":
            out.append(b)
    return out


def _stub_new_id(beads: list[dict[str, Any]]) -> str:
    seq = _next_seq[0]
    _next_seq[0] += 1
    return f"b-{seq:04d}"


def _stub_create(title: str, **kw: Any) -> dict[str, Any]:
    with _stub_lock:
        beads = _stub_load()
        bead = {
            "id": _stub_new_id(beads),
            "title": title,
            "product": kw.get("product", ""),
            "repo": kw.get("repo", ""),
            "issue_url": kw.get("issue_url", ""),
            "status": "open",
            "priority": kw.get("priority", "p2"),
            "deps": list(kw.get("deps", [])),
            "claim": None,
            "pr_url": "",
            "test_evidence": "",
            "human_approval": False,
            "decisions": [],
            "rejected_approaches": [],
            "lesson": "",
            "dolt_rev": "stub",
            "created": _now(),
            "updated": _now(),
        }
        beads.append(bead)
        _stub_save(beads)
        return dict(bead)


# ---------------------------------------------------------------------------
# real backend (`bd` CLI) - flags to confirm in Phase 0

def _run(argv: list[str], *, cwd: str | None = None, timeout: int = 90) -> dict[str, Any]:
    import platform
    bd_name = _bd()
    resolved = shutil.which(bd_name)
    if not resolved:
        raise ToolchainUnavailable(f"`{bd_name}` CLI is not installed")
    # On Windows, npm-installed CLIs are .CMD shims that need shell=True
    use_shell = (
        platform.system() == "Windows"
        and resolved.upper().endswith((".CMD", ".BAT"))
    )
    proc = subprocess.run(
        [resolved, *argv],
        cwd=cwd or None,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=use_shell,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise BeadsError(f"bd {' '.join(argv)} failed: {detail}")
    return _parse(proc.stdout)


def _parse(out: str) -> Any:
    out = (out or "").strip()
    if not out:
        return {}
    try:
        return json.loads(out)
    except ValueError:
        return {"raw": out}


def _cmd_create(title: str, **kw: Any) -> dict[str, Any]:
    # NOTE: confirm exact subcommand/flags against the installed `bd`.
    argv = ["new", "--title", title, "--json"]
    for k, flag in (("repo", "--repo"), ("priority", "--priority"), ("product", "--product")):
        if kw.get(k):
            argv += [flag, str(kw[k])]
    if kw.get("issue_url"):
        argv += ["--external-ref", str(kw["issue_url"])]
    return _run(argv, cwd=kw.get("_store"))


def _cmd_list(_cwd: str | None) -> list[dict[str, Any]]:
    data = _run(["list", "--json"], cwd=_cwd)
    if isinstance(data, list):
        return data
    return data.get("beads", data.get("items", []))


def _cmd_ready(cwd: str | None) -> list[dict[str, Any]]:
    data = _run(["ready", "--json"], cwd=cwd)
    if isinstance(data, list):
        return data
    return data.get("beads", data.get("items", []))


def _cmd_claim(cwd: str | None) -> dict[str, Any] | None:
    """``bd ready --claim`` - the atomic anchor from the design doc."""
    data = _run(["ready", "--claim", "--json"], cwd=cwd)
    if isinstance(data, list):
        return data[0] if data else None
    if isinstance(data, dict):
        return data.get("bead", data) if data else None
    return None


def _cmd_update(bid: str, fields: dict[str, Any], cwd: str | None) -> dict[str, Any]:
    argv = ["update", bid, "--json"]
    flag_map = {
        "status": "--status", "title": "--title", "priority": "--priority",
        "pr_url": "--pr-url", "test_evidence": "--evidence",
    }
    for k, v in fields.items():
        flag = flag_map.get(k)
        if flag and v is not None:
            argv += [flag, str(v)]
    return _run(argv, cwd=cwd)


def _cmd_done(bid: str, cwd: str | None) -> dict[str, Any]:
    return _run(["done", bid, "--json"], cwd=cwd)


def _cmd_sync(direction: str, cwd: str | None) -> dict[str, Any]:
    return _run(["sync", f"--{direction}", "--json"], cwd=cwd)


# ---------------------------------------------------------------------------
# public ops

def _store() -> str | None:
    return config.load().get("store_path") or None


def create_bead(
    title: str,
    *,
    repo: str = "",
    issue_url: str = "",
    priority: str = "p2",
    deps: list[str] | None = None,
    product: str = "",
) -> dict[str, Any]:
    """Create (or, with a stub) add a bead. The real path shells to ``bd new``."""
    deps = list(deps or [])
    if _using_stub():
        return _stub_create(title, repo=repo, issue_url=issue_url, priority=priority, deps=deps, product=product)
    return _cmd_create(
        title,
        repo=repo,
        issue_url=issue_url,
        priority=priority,
        product=product,
        _store=_store(),
    )


def list_beads() -> list[dict[str, Any]]:
    if _using_stub():
        return _stub_load()
    return _cmd_list(_store())


def ready() -> list[dict[str, Any]]:
    """The ready frontier: open beads whose dependencies are all done."""
    if _using_stub():
        return _stub_ready(_stub_load())
    return _cmd_ready(_store())


def claim(owner: str = "") -> dict[str, Any] | None:
    """Atomically claim the next ready bead (``bd ready --claim``).

    Returns the claimed bead, or ``None`` when the frontier is empty.
    """
    if _using_stub():
        with _stub_lock:
            beads = _stub_load()
            frontier = _stub_ready(beads)
            if not frontier:
                return None
            bead = frontier[0]
            lease = config.load().get("lease_seconds", 900)
            bead["status"] = "claimed"
            bead["claim"] = {
                "owner": owner,
                "expires": (datetime.now(timezone.utc) + timedelta(seconds=lease)).isoformat(),
            }
            bead["updated"] = _now()
            _stub_save(beads)
            return dict(bead)
    return _cmd_claim(_store())


def update(bid: str, **fields: Any) -> dict[str, Any]:
    """Merge *fields* (status, title, priority, pr_url, test_evidence) onto a bead."""
    if _using_stub():
        with _stub_lock:
            beads = _stub_load()
            for b in beads:
                if b.get("id") == bid:
                    for k, v in fields.items():
                        if k in b and v is not None:
                            b[k] = v
                    b["updated"] = _now()
                    _stub_save(beads)
                    return dict(b)
        return {"id": bid, **fields}
    return _cmd_update(bid, fields, _store())


def close(bid: str) -> dict[str, Any]:
    """Mark a bead done (``bd done``). Call only after the gate is satisfied."""
    if _using_stub():
        with _stub_lock:
            beads = _stub_load()
            for b in beads:
                if b.get("id") == bid:
                    b["status"] = "done"
                    b["claim"] = None
                    b["updated"] = _now()
                    _stub_save(beads)
                    return dict(b)
            return {"id": bid, "status": "done"}
        return {"id": bid, "status": "done"}
    return _cmd_done(bid, _store())


def sync(direction: str = "push") -> dict[str, Any]:
    """Push/pull the ledger through Dolt. A stub sync is a no-op, clearly flagged."""
    if _using_stub():
        return {"ok": True, "synced": False, "direction": direction, "note": "dry-run stub (no Dolt)"}
    return _cmd_sync(direction, _store())
