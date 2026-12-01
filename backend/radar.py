"""Reach Issue Radar's store layer in-process, degrading gracefully when it is off.

Reuses the companion's pattern: in-process apps are namespaced as
``_kirocrew_app_<app>.*``. When Issue Radar is enabled its modules are resident
and we read from them; when it is off every function answers "unavailable"/``[]``
and intake degrades to manual bead creation only.

NOTE: the exact open-issue enumeration API on Issue Radar's store is not verified
here - :func:`eligible_issues` tries the known shapes and degrades to ``[]`` so a
shape mismatch never breaks intake. Confirm the shape against the running IR
version.
"""

from __future__ import annotations

import sys
from typing import Any

_PREFIX = "_kirocrew_app_issue-radar."


def _module(dotted: str) -> Any | None:
    return sys.modules.get(f"{_PREFIX}{dotted}")


def available() -> bool:
    """True when Issue Radar's provider, store and crew_store modules are resident."""
    return (
        _module("provider") is not None
        and _module("store") is not None
        and _module("crew_store") is not None
    )


def eligible_issues(
    owner: str,
    repo: str,
    provider: str = "github",
    host: str = "github.com",
    labels: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Best-effort list of open, in-scope issues Issue Radar is tracking.

    Tries the known store shapes and degrades to ``[]`` on any absence or error,
    so a shape mismatch never breaks intake. Each item is normalized to
    ``{number, title, url, labels[]}``.
    """
    store = _module("store")
    if store is None:
        return []

    fn: Any = None
    for name in ("open_issues", "list_issues", "list_open_issues", "issues"):
        cand = getattr(store, name, None)
        if callable(cand):
            fn = cand
            break
    if fn is None:
        return []

    raw: Any = []
    try:
        root = store.provider_root(owner, repo, provider=provider, host=host)
        try:
            raw = fn(owner, repo, root)
        except TypeError:
            raw = fn(owner, repo)
    except Exception:  # noqa: BLE001 - a store read must never break intake
        try:
            raw = fn(owner, repo)
        except Exception:  # noqa: BLE001
            return []

    if not isinstance(raw, list):
        return []

    want = set(labels or [])
    out: list[dict[str, Any]] = []
    for it in raw:
        if not isinstance(it, dict):
            continue
        labels_list = it.get("labels") or []
        names = {(l.get("name") if isinstance(l, dict) else str(l)) for l in labels_list}
        if want and not (want & names):
            continue
        number = it.get("number")
        out.append(
            {
                "number": number,
                "title": it.get("title", ""),
                "url": it.get("url") or f"https://{host}/{owner}/{repo}/issues/{number}",
                "labels": sorted(n for n in names if n),
            }
        )
    return out
