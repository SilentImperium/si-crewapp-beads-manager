"""Best-effort GitHub reads for the completion gate: PR-merged state and CI
status on a pull request.

Uses only the standard library (``urllib``) + the app's configured token, so the
app has no external HTTP dependency. When there is no token or the network
fails, every read returns ``known: False`` so the gate reports "unverifiable"
rather than failing hard. ``post_pr_comment`` is the opt-in post-back of a PR URL
to an issue.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

from . import config

_BASE = "https://api.github.com"


def _parse_ref(url: str) -> tuple[str, str, str] | None:
    """``https://<host>/<owner>/<repo>/(pull|issues)/<n>`` -> (owner, repo, number)."""
    parts = urllib.parse.urlsplit(url)
    segs = [s for s in parts.path.split("/") if s]
    if len(segs) >= 4 and segs[2] in ("pull", "issues"):
        return segs[0], segs[1], segs[3]
    return None


def _get(path: str) -> Any:
    token = config.load().get("github_token", "")
    req = urllib.request.Request(
        _BASE + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "si-crewapp-beads-manager"},
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def pr_merged(pr_url: str) -> dict[str, Any]:
    """Whether the PR at *pr_url* is merged. ``known: False`` when it cannot be read."""
    parsed = _parse_ref(pr_url)
    if not parsed:
        return {"known": False, "merged": False}
    o, r, n = parsed
    try:
        data = _get(f"/repos/{o}/{r}/pulls/{n}")
        return {"known": True, "merged": data.get("state") == "merged"}
    except Exception:  # noqa: BLE001 - any read failure is "unverifiable", not fatal
        return {"known": False, "merged": False}


def ci_green(pr_url: str) -> dict[str, Any]:
    """Whether the head commit of the PR has a successful overall status."""
    parsed = _parse_ref(pr_url)
    if not parsed:
        return {"known": False, "green": False}
    o, r, n = parsed
    try:
        pr = _get(f"/repos/{o}/{r}/pulls/{n}")
        sha = (pr.get("head") or {}).get("sha")
        if not sha:
            return {"known": False, "green": False}
        status = _get(f"/repos/{o}/{r}/commits/{sha}/status")
        return {"known": True, "green": status.get("state") == "success"}
    except Exception:  # noqa: BLE001
        return {"known": False, "green": False}


def post_pr_comment(issue_url: str, body: str) -> bool:
    """Opt-in: post *body* (e.g. a PR URL) as a comment on the issue. Best-effort."""
    parsed = _parse_ref(issue_url)
    if not parsed:
        return False
    o, r, n = parsed
    token = config.load().get("github_token", "")
    req = urllib.request.Request(
        f"{_BASE}/repos/{o}/{r}/issues/{n}/comments",
        data=json.dumps({"body": body}).encode("utf-8"),
        headers={"Accept": "application/vnd.github+json", "User-Agent": "si-crewapp-beads-manager",
                 "Content-Type": "application/json"},
        method="POST",
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()
            return True
    except Exception:  # noqa: BLE001
        return False
