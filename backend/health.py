"""Toolchain + integration health diagnostics with remediation hints.

Each check returns a dict:
    {id, label, status, detail, remediate}

``status`` is one of: ``ok``, ``missing``, ``warn``, ``off``, ``unreachable``.
``remediate`` is a human-readable command or instruction (``None`` when the
check passes). The UI renders these as a dashboard with copyable fix commands.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from typing import Any

from . import beads, config, radar

_SYSTEM = platform.system()  # "Windows", "Linux", "Darwin"


def _is_windows() -> bool:
    return _SYSTEM == "Windows"


# ---------------------------------------------------------------------------
# individual checks


def _check_bd() -> dict[str, Any]:
    """Is the bd CLI installed and executable?"""
    bd_name = beads._bd()
    resolved = shutil.which(bd_name)
    if resolved:
        return {
            "id": "bd_cli",
            "label": "Beads CLI (bd)",
            "status": "ok",
            "detail": f"Found at {resolved}",
            "remediate": None,
        }
    # Build the install command for the current OS
    if _is_windows():
        cmd = "npm install -g @beads/bd"
    else:
        cmd = "brew install beads"
    return {
        "id": "bd_cli",
        "label": "Beads CLI (bd)",
        "status": "missing",
        "detail": f"`{bd_name}` not found on PATH",
        "remediate": cmd,
    }


def _check_dolt() -> dict[str, Any]:
    """Is Dolt installed?"""
    resolved = shutil.which("dolt")
    if resolved:
        return {
            "id": "dolt",
            "label": "Dolt",
            "status": "ok",
            "detail": f"Found at {resolved}",
            "remediate": None,
        }
    if _is_windows():
        cmd = "winget install Dolt.Dolt"
    elif _SYSTEM == "Darwin":
        cmd = "brew install dolt"
    else:
        cmd = "curl -s https://repo.dolthub.com/install.sh | bash"
    return {
        "id": "dolt",
        "label": "Dolt",
        "status": "missing",
        "detail": "`dolt` not found on PATH",
        "remediate": cmd,
    }


def _check_dolt_server(cfg: dict[str, Any]) -> dict[str, Any]:
    """Can we reach the Dolt server?"""
    url = (cfg.get("dolt_url") or "").strip()
    if not url:
        return {
            "id": "dolt_server",
            "label": "Dolt server",
            "status": "off",
            "detail": "No dolt_url configured",
            "remediate": "dolt sql -server --port 3306  (then set dolt_url in Settings)",
        }
    # Try a quick TCP connect (non-blocking, 2s timeout)
    import socket
    from urllib.parse import urlparse

    parsed = urlparse(url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 3306
    try:
        with socket.create_connection((host, port), timeout=2):
            return {
                "id": "dolt_server",
                "label": "Dolt server",
                "status": "ok",
                "detail": f"Connected to {host}:{port}",
                "remediate": None,
            }
    except OSError:
        return {
            "id": "dolt_server",
            "label": "Dolt server",
            "status": "unreachable",
            "detail": f"Cannot reach {host}:{port}",
            "remediate": f"dolt sql -server --port {port}",
        }


def _check_store(cfg: dict[str, Any]) -> dict[str, Any]:
    """Is the factory-ledger store initialized?"""
    store_path = (cfg.get("store_path") or "").strip()
    if not store_path:
        return {
            "id": "store",
            "label": "Factory-ledger store",
            "status": "off",
            "detail": "No store_path configured",
            "remediate": "mkdir si-factory-ledger && cd si-factory-ledger && git init && bd init\nThen set store_path in Settings",
        }
    # Check if .beads/ exists in the store
    from pathlib import Path

    beads_dir = Path(store_path) / ".beads"
    if beads_dir.is_dir():
        return {
            "id": "store",
            "label": "Factory-ledger store",
            "status": "ok",
            "detail": f".beads/ found at {store_path}",
            "remediate": None,
        }
    # Store dir exists but no .beads/
    if Path(store_path).is_dir():
        return {
            "id": "store",
            "label": "Factory-ledger store",
            "status": "warn",
            "detail": f"Directory exists but no .beads/ in {store_path}",
            "remediate": f"cd {store_path} && bd init",
        }
    return {
        "id": "store",
        "label": "Factory-ledger store",
        "status": "missing",
        "detail": f"Path does not exist: {store_path}",
        "remediate": f"mkdir {store_path} && cd {store_path} && git init && bd init",
    }


def _check_dry_run(cfg: dict[str, Any]) -> dict[str, Any]:
    """Is dry-run mode active?"""
    if cfg.get("dry_run"):
        return {
            "id": "dry_run",
            "label": "Dry-run mode",
            "status": "ok",
            "detail": "Active — using local JSON stub (no bd/Dolt needed)",
            "remediate": None,
        }
    return {
        "id": "dry_run",
        "label": "Dry-run mode",
        "status": "off",
        "detail": "Inactive — real bd CLI required",
        "remediate": "Enable dry_run in Settings (or install bd + Dolt)",
    }


def _check_github_token(cfg: dict[str, Any]) -> dict[str, Any]:
    """Is a GitHub token configured?"""
    if cfg.get("github_token"):
        return {
            "id": "github_token",
            "label": "GitHub token",
            "status": "ok",
            "detail": "Token configured (PR/CI reads enabled)",
            "remediate": None,
        }
    return {
        "id": "github_token",
        "label": "GitHub token",
        "status": "missing",
        "detail": "No token — completion gate PR/CI legs will be unverifiable",
        "remediate": "Set a GitHub PAT in Settings → github_token",
    }


def _check_radar() -> dict[str, Any]:
    """Is Issue Radar available in-process?"""
    if radar.available():
        return {
            "id": "radar",
            "label": "Issue Radar",
            "status": "ok",
            "detail": "Available in-process (intake enabled)",
            "remediate": None,
        }
    return {
        "id": "radar",
        "label": "Issue Radar",
        "status": "off",
        "detail": "Not loaded — intake degrades to manual bead creation",
        "remediate": "Enable the Issue Radar app in the gateway",
    }


# ---------------------------------------------------------------------------
# aggregate


def diagnose() -> dict[str, Any]:
    """Run all checks and return the structured health report."""
    cfg = config.load()
    checks = [
        _check_bd(),
        _check_dolt(),
        _check_dolt_server(cfg),
        _check_store(cfg),
        _check_dry_run(cfg),
        _check_github_token(cfg),
        _check_radar(),
    ]
    # Overall readiness: ready if dry_run OR (bd installed AND store ok)
    bd_ok = checks[0]["status"] == "ok"
    store_ok = checks[3]["status"] == "ok"
    dry = bool(cfg.get("dry_run"))
    ready = dry or (bd_ok and store_ok)
    mode = "dry-run" if dry else ("live" if ready else "degraded")
    return {
        "checks": checks,
        "ready": ready,
        "mode": mode,
        "os": _SYSTEM,
    }
