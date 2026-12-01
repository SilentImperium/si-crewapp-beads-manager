"""HTTP routes for SI Beads Manager, served in-process by the gateway.

Mounted at ``/api/apps/si-crewapp-beads-manager/``. Each handler takes an aiohttp
``request`` plus the app ``ctx`` (current gateways pass it; older ones don't) and
returns a ``web.json_response``. The routes:

    GET  /beads            -> {toolchain, beads[], ready[], count, last_sync}
    POST /beads            {title, repo, issue_url, priority, deps, product} -> {ok, bead}
    POST /sync             {direction}      -> {ok, direction, result}
    POST /claim            {owner}         -> {ok, empty?, bead?, task?, lease_expires}
    POST /heartbeat        {bead_id, owner}-> {ok, lease_expires}
    POST /complete         {bead_id, pr_url, test_evidence} -> gate verdict
    POST /approve          {bead_id, approved} -> {ok, human_approval}
    GET  /intake           (?owner&repo&provider&host) -> {radar_available, eligible[], mapped[]}
    GET  /learnings        (?q=&product=)  -> {items[], by_product, count}
    GET  /health           -> {toolchain, github, radar}
    GET  /config           -> config (token masked)
    POST /config           {fields}        -> config (token masked)

Graceful degradation: when the toolchain is off, beads ops that require it return
a 200 with a ``toolchain_ready: false`` flag (like radar-companion's
``radar_available``) rather than a 500, so the UI can show a "not ready" state.
"""

from __future__ import annotations

import logging
from typing import Any

from aiohttp import web

from . import _host, beads, claims, config, gates, github, learn, ledger, radar

logger = logging.getLogger("kirocrew.app.si-crewapp-beads-manager")


async def _body(request: web.Request) -> dict[str, Any]:
    try:
        data = await request.json()
    except Exception:  # noqa: BLE001 - a non-JSON body is just "no fields"
        return {}
    return data if isinstance(data, dict) else {}


def _toolchain() -> dict[str, Any]:
    return beads.probe()


def _last_sync() -> str | None:
    for e in ledger.load():
        if e.get("last_sync"):
            return e["last_sync"]
    return None


# -- beads -----------------------------------------------------------------

async def _beads(request: web.Request, ctx: Any = None) -> web.Response:
    tc = _toolchain()
    last_sync = _last_sync()
    if not tc["ready"]:
        return web.json_response(
            {"toolchain": tc, "beads": [], "ready": [], "count": 0, "last_sync": last_sync}
        )
    try:
        all_beads = beads.list_beads()
        ready = beads.ready()
    except beads.BeadsError as exc:
        return web.json_response(
            {"toolchain": tc, "beads": [], "ready": [], "count": 0, "last_sync": last_sync, "error": str(exc)}
        )
    return web.json_response(
        {"toolchain": tc, "beads": all_beads, "ready": ready, "count": len(all_beads), "last_sync": last_sync}
    )


async def _beads_create(request: web.Request, ctx: Any = None) -> web.Response:
    body = await _body(request)
    title = str(body.get("title") or "").strip()
    if not title:
        return web.json_response({"error": "title is required"}, status=400)
    tc = _toolchain()
    if not tc["ready"]:
        return web.json_response({"ok": False, "toolchain_ready": False, "reason": tc["reason"] or "toolchain not ready"})
    try:
        bead = beads.create_bead(
            title,
            repo=str(body.get("repo") or ""),
            issue_url=str(body.get("issue_url") or ""),
            priority=str(body.get("priority") or "p2"),
            deps=list(body.get("deps") or []),
            product=str(body.get("product") or ""),
        )
    except beads.BeadsError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=500)
    if bead.get("issue_url"):
        ledger.upsert(
            {
                "bead_id": bead.get("id"),
                "issue_url": bead["issue_url"],
                "repo": bead.get("repo"),
                "product": bead.get("product"),
                "status": "open",
            }
        )
    return web.json_response({"ok": True, "bead": bead})


async def _sync(request: web.Request, ctx: Any = None) -> web.Response:
    body = await _body(request)
    direction = str(body.get("direction") or "push")
    tc = _toolchain()
    if not tc["ready"]:
        return web.json_response({"ok": False, "toolchain_ready": False, "reason": tc["reason"] or "toolchain not ready"})
    try:
        result = beads.sync(direction)
    except beads.BeadsError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=500)
    ledger.mark_sync()
    return web.json_response({"ok": True, "direction": direction, "result": result})


# -- dispatch --------------------------------------------------------------

async def _claim(request: web.Request, ctx: Any = None) -> web.Response:
    body = await _body(request)
    owner = str(body.get("owner") or "operator")
    tc = _toolchain()
    if not tc["ready"]:
        return web.json_response({"ok": False, "toolchain_ready": False, "reason": tc["reason"] or "toolchain not ready"})
    return web.json_response(claims.claim_next(owner))


async def _heartbeat(request: web.Request, ctx: Any = None) -> web.Response:
    body = await _body(request)
    bid = str(body.get("bead_id") or "")
    if not bid:
        return web.json_response({"error": "bead_id is required"}, status=400)
    owner = str(body.get("owner") or "operator")
    return web.json_response(claims.heartbeat(bid, owner))


async def _complete(request: web.Request, ctx: Any = None) -> web.Response:
    body = await _body(request)
    bid = str(body.get("bead_id") or "")
    if not bid:
        return web.json_response({"error": "bead_id is required"}, status=400)
    pr_url = str(body.get("pr_url") or "")
    evidence = str(body.get("test_evidence") or "")
    if pr_url:
        ledger.set_pr(bid, pr_url)
    if evidence:
        try:
            beads.update(bid, test_evidence=evidence)
        except beads.BeadsError:
            pass
    entry = ledger.by_bead(bid)
    bead: dict[str, Any] = {}
    try:
        for b in beads.list_beads():
            if str(b.get("id")) == bid:
                bead = b
                break
    except beads.BeadsError:
        pass
    verdict = gates.evaluate(bead, entry)
    if verdict["satisfied"]:
        try:
            beads.close(bid)
            ledger.release(bid)
            if entry and entry.get("issue_url"):
                try:
                    github.post_pr_comment(entry["issue_url"], f"Bead {bid} closed. PR: {pr_url or '(see bead)'}")
                except Exception:  # noqa: BLE001 - post-back is opt-in best-effort
                    pass
        except beads.BeadsError as exc:
            return web.json_response({"ok": False, "bead_id": bid, "error": str(exc)}, status=500)
        ledger.mark_sync()
        return web.json_response({"ok": True, "bead_id": bid, "closed": True, "gate": verdict})
    return web.json_response({"ok": True, "bead_id": bid, "closed": False, "gate": verdict})


async def _approve(request: web.Request, ctx: Any = None) -> web.Response:
    body = await _body(request)
    bid = str(body.get("bead_id") or "")
    if not bid:
        return web.json_response({"error": "bead_id is required"}, status=400)
    approved = bool(body.get("approved", True))
    ledger.set_approval(bid, approved)
    return web.json_response({"ok": True, "bead_id": bid, "human_approval": approved})


# -- intake / learnings / health / config ----------------------------------

async def _intake(request: web.Request, ctx: Any = None) -> web.Response:
    cfg = config.load()
    labels = cfg.get("ir_labels") or []
    owner = request.query.get("owner") or ""
    repo = request.query.get("repo") or ""
    provider = request.query.get("provider") or "github"
    host = request.query.get("host") or "github.com"
    eligible = radar.eligible_issues(owner, repo, provider, host, labels) if (owner and repo) else []
    mapped: list[dict[str, Any]] = []
    for it in eligible:
        entry = ledger.find_by_issue(it["url"])
        mapped.append(
            {"issue": it, "bead_id": entry.get("bead_id") if entry else None, "mapped": entry is not None}
        )
    return web.json_response(
        {"radar_available": radar.available(), "labels": labels, "eligible": eligible, "mapped": mapped}
    )


async def _learnings(request: web.Request, ctx: Any = None) -> web.Response:
    q = request.query.get("q") or ""
    product = request.query.get("product") or ""
    return web.json_response(learn.collect(query=q, product=product))


async def _health(request: web.Request, ctx: Any = None) -> web.Response:
    cfg = config.load()
    return web.json_response(
        {
            "toolchain": _toolchain(),
            "github": {"token": bool(cfg.get("github_token"))},
            "radar": radar.available(),
            "dolt_url": cfg.get("dolt_url", ""),
        }
    )


def _safe_config(cfg: dict[str, Any]) -> dict[str, Any]:
    safe = {k: v for k, v in cfg.items() if k != "github_token"}
    safe["github_token_set"] = bool(cfg.get("github_token"))
    return safe


async def _config_get(request: web.Request, ctx: Any = None) -> web.Response:
    return web.json_response(_safe_config(config.load()))


async def _config_set(request: web.Request, ctx: Any = None) -> web.Response:
    body = await _body(request)
    cfg = config.update(**body)
    return web.json_response(_safe_config(cfg))


def register_routes(ctx: Any) -> list[_host.Route]:
    """The ``backend.hooks.routes`` hook: bind *ctx* and return the route records."""
    _host.bind(ctx)
    return [
        _host.Route("GET", "beads", _beads),
        _host.Route("POST", "beads", _beads_create),
        _host.Route("POST", "sync", _sync),
        _host.Route("POST", "claim", _claim),
        _host.Route("POST", "heartbeat", _heartbeat),
        _host.Route("POST", "complete", _complete),
        _host.Route("POST", "approve", _approve),
        _host.Route("GET", "intake", _intake),
        _host.Route("GET", "learnings", _learnings),
        _host.Route("GET", "health", _health),
        _host.Route("GET", "config", _config_get),
        _host.Route("POST", "config", _config_set),
    ]
