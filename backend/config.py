"""App settings for SI Beads Manager, stored at ``<app data dir>/config.json``.

Holds the toolchain + integration settings the app needs at runtime: the Dolt
server URL, the central factory-ledger store path, a GitHub token (for the
PR-merged / CI-status reads the completion gate relies on), the Issue Radar
label scope for auto-intake, the default claim-lease length, and a ``dry_run``
flag that lets the whole loop run against a local stub when ``bd`` is not
installed.

Every key has a default; a missing or corrupt file yields the defaults, so the
app is always operable.
"""

from __future__ import annotations

import json
import threading
from typing import Any

from ._host import app_data_dir

_lock = threading.Lock()

SCHEMA = "si-crewapp-beads-manager/config@1"

DEFAULTS: dict[str, Any] = {
    "dolt_url": "",            # e.g. http://127.0.0.1:5001 (a running Dolt server)
    "store_path": "",          # the central factory-ledger store (a git+dolt repo)
    "github_token": "",        # for PR-merged + CI-status reads
    "ir_labels": ["bug", "good first issue"],  # Issue Radar intake label scope
    "lease_seconds": 900,      # default claim-lease length
    "dry_run": False,          # run the loop against a local stub when `bd` is absent
}


def path() -> Any:
    return app_data_dir() / "config.json"


def load() -> dict[str, Any]:
    """The current settings (defaults merged with any stored overrides)."""
    p = path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            merged = dict(DEFAULTS)
            for k in DEFAULTS:
                if k in data:
                    merged[k] = data[k]
            return merged
    except (OSError, ValueError):
        pass
    return dict(DEFAULTS)


def update(**fields: Any) -> dict[str, Any]:
    """Persist the given setting overrides and return the full config."""
    with _lock:
        cfg = load()
        for k, v in fields.items():
            if k in DEFAULTS:
                cfg[k] = v
        _write(cfg)
    return cfg


def _write(cfg: dict[str, Any]) -> None:
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    tmp.replace(p)
