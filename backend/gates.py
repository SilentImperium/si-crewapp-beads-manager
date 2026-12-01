"""The hard completion gate: a bead closes only when its PR is merged AND CI is
green AND a human has approved.

PR-merged and CI state come from :mod:`github` (best-effort - they report
``known: False`` when there is no token or the network is unreachable, which the
gate surfaces as a blocker rather than a hard failure). The human-approval leg
comes from the ledger. :func:`evaluate` is pure and easy to unit-test.
"""

from __future__ import annotations

from typing import Any

from . import github


def evaluate(bead: dict[str, Any], entry: dict[str, Any] | None) -> dict[str, Any]:
    """Evaluate the gate for *bead* given its ledger *entry*.

    Returns ``{satisfied, legs, blockers}`` where ``legs`` reports each leg's
    value + whether it was verifiable, and ``blockers`` lists the unmet legs in
    plain language.
    """
    entry = entry or {}
    pr_url = str(entry.get("pr_url") or bead.get("pr_url") or "")

    merged = {"known": False, "merged": False}
    ci = {"known": False, "green": False}
    if pr_url:
        merged = github.pr_merged(pr_url)
        ci = github.ci_green(pr_url)

    approval = bool(entry.get("human_approval") or bead.get("human_approval"))

    legs = {
        "merged": merged,
        "tests": ci,
        "approval": {"known": True, "approved": approval},
    }

    blockers: list[str] = []
    if not pr_url:
        blockers.append("no PR linked")
    else:
        if not merged.get("known"):
            blockers.append("PR merge state unverifiable (no token or network)")
        elif not merged.get("merged"):
            blockers.append("PR not merged")
        if not ci.get("known"):
            blockers.append("CI status unverifiable (no token or network)")
        elif not ci.get("green"):
            blockers.append("CI not green")
    if not approval:
        blockers.append("no human approval")

    satisfied = not blockers
    return {"satisfied": bool(satisfied), "legs": legs, "blockers": blockers}
