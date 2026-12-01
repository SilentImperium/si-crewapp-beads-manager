"""The three ``backend.hooks`` entries: ``routes``, ``on_startup``, ``on_shutdown``.

The gateway executes this file once per hook entry, so it holds no state of its
own; the route records live in :mod:`routes`. On startup the app probes the
toolchain (``bd`` + Dolt + ``dry_run``) and logs its readiness, so an operator
can see at a glance whether the ledger is live or degrading to the stub. There
is no long-running background work to stop, so shutdown is a no-op.
"""

from __future__ import annotations

import logging
from typing import Any

from . import _host, beads, routes

logger = logging.getLogger("kirocrew.app.si-crewapp-beads-manager")


def register_routes(ctx: Any) -> list[_host.Route]:
    """``hooks.routes``: bind *ctx* and return this app's route records."""
    return routes.register_routes(ctx)


async def on_startup(ctx: Any) -> None:
    probe = beads.probe()
    if probe["ready"]:
        mode = "dry-run stub" if probe["dry_run"] else ("bd + Dolt" if probe["dolt"] else "bd (no dolt on PATH)")
        logger.info("beads-manager: started (ledger live via %s)", mode)
    else:
        logger.warning("beads-manager: started in read-only mode - %s", probe["reason"] or "toolchain not ready")


async def on_shutdown(ctx: Any) -> None:
    """No runtime to stop."""
    logger.debug("beads-manager: stopped")
