"""The Kiro Crew gateway seam for SI Beads Manager, in one module.

An external app's Python runs inside the gateway process. This app needs exactly
two host surfaces:

1. The App Kit context handed to its hooks (``ctx``): the data directory
   (``ctx.data_dir``), which holds the app's ledger, config and (in dry-run) the
   stub beads store.
2. The route records the gateway's ``RouteRegistry`` accepts (App Kit level 1):
   a frozen :class:`Route` with a ``method``, a ``path`` (relative to
   ``/api/apps/si-crewapp-beads-manager``) and a ``handler`` callable as
   ``handler(request, ctx)`` (current gateways pass the app context; older ones
   call ``handler(request)`` - handlers accept the context optionally).

Everything else the app does - shelling to the ``bd`` CLI, reaching Issue Radar
in-process - lives in the other modules. Nothing in this module imports
``kiro_crew``.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("kirocrew.app.si-crewapp-beads-manager")

APP_NAME = "si-crewapp-beads-manager"


@dataclass(frozen=True)
class Route:
    """One route record for the gateway's ``RouteRegistry``.

    ``path`` is relative to ``/api/apps/si-crewapp-beads-manager``; ``handler``
    is called as ``handler(request, ctx)`` (or ``handler(request)`` on older
    gateways) and returns a web response.
    """

    method: str
    path: str
    handler: Callable[..., Any]


_bound_lock = threading.Lock()
_bound_ctx: Any | None = None


def bind(ctx: Any) -> None:
    """Make *ctx* the context every host read below consults."""
    global _bound_ctx
    with _bound_lock:
        _bound_ctx = ctx


def bound() -> Any | None:
    """The context :func:`bind` installed, or ``None`` before ``register_routes``."""
    with _bound_lock:
        return _bound_ctx


def app_data_dir() -> Path:
    """The app's data directory (``ctx.data_dir``), created on first use.

    Falls back to a local ``.data`` directory next to the backend package when
    the gateway context has no ``data_dir`` (e.g. older gateways or standalone
    runs), so the app is always operable.
    """
    ctx = bound()
    data_dir = getattr(ctx, "data_dir", None) if ctx is not None else None
    if data_dir is None:
        # Fallback: <backend>/../.data  (i.e. the app root)
        data_dir = str(Path(__file__).resolve().parent.parent / ".data")
    path = Path(data_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path
