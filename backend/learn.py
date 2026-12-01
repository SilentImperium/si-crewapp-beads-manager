"""Cross-product learnings: pull decisions/lessons off beads and group them,
plus an opt-in distill that hands a lesson to Crew's shared memory.

This is the "learnings from all products and projects" surface. It reads the
work-attached learnings (decisions, rejected approaches, lesson) that beads
carry; because the store is single + cross-repo, they are naturally visible
across every product. The distill bridge to Crew's native memory is opt-in and
not yet wired to the real memory API (Phase 5); for now it records intent.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from . import beads

logger = logging.getLogger("kirocrew.app.si-crewapp-beads-manager")


def collect(query: str = "", product: str = "") -> dict[str, Any]:
    """All beads that carry a lesson or decisions, optionally filtered.

    *query* is a case-insensitive substring over the whole bead; *product*
    narrows to one product. Returns ``{items[], by_product, count}``.
    """
    items: list[dict[str, Any]] = []
    for b in beads.list_beads():
        lesson = str(b.get("lesson") or "").strip()
        decisions = b.get("decisions") or []
        if not (lesson or decisions):
            continue
        if product and b.get("product") != product:
            continue
        if query and query.lower() not in json.dumps(b).lower():
            continue
        items.append(
            {
                "bead_id": b.get("id"),
                "product": b.get("product") or "unspecified",
                "repo": b.get("repo"),
                "status": b.get("status"),
                "lesson": lesson,
                "decisions": decisions,
                "rejected_approaches": b.get("rejected_approaches") or [],
                "updated": b.get("updated"),
            }
        )
    by_product: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        by_product.setdefault(it["product"], []).append(it)
    return {"items": items, "by_product": by_product, "count": len(items)}


def distill(bid: str, note: str) -> dict[str, Any]:
    """Opt-in: hand a bead's lesson to Crew's shared memory.

    The real Crew memory API wiring is a Phase 5 TODO; for now this records the
    intent and logs it, keeping the boundary clean (beads = work-attached
    learnings; Crew memory = standing knowledge).
    """
    logger.info("distill bead %s -> crew shared memory (bridge not wired yet): %s", bid, note)
    return {
        "ok": True,
        "bead_id": bid,
        "note": note,
        "delivered": False,
        "reason": "Crew memory bridge not wired yet",
    }
