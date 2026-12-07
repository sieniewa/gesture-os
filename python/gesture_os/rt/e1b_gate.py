"""E1b gate record check for external actions (M10; moved here from safeguards.py in M14, ADR-001, unchanged).

A software block only: it certifies nothing. `safeguards.e1b_permitted` is the same function (re-exported).

M14a review: this checker is an ADMINISTRATIVE software gate. It checks the shape and fields of a dictionary; it is not
independent proof that a genuine human signed anything. Before any future external-action test, an independently reviewed
deployment record is required, bound to the exact receiver and target permissions, the immutable interaction-configuration
fingerprint, the actual C1 policy, the runtime supervisor, the reviewed handler implementation and the actual safety-review
evidence (docs/m14a/runtime-safety.md, review C). No production authorization system is built before it is needed."""
from __future__ import annotations
import datetime as _dt

E1B_SCHEMA = "gesture-os/e1b-gate@1"
E1B_CHECKS = (
    ("E1B-1", "rejection/activation thresholds frozen (interaction_config_id) and the shadow-mode false-activation estimate reviewed"),
    ("E1B-2", "receiver-side safe stop verified: every clutch release stopped within 100 ms, zero failures (A6 census)"),
    ("E1B-3", "action allow-list limited to non-destructive, reversible actions; handlers reviewed"),
    ("E1B-4", "kill switch tested: disarm and dispatcher disable from the experimenter station"),
    ("E1B-5", "wear-safety sign-off valid for the device configuration (body-worn sessions)"),
    ("E1B-6", "A2 observation plan registered before enabling (gesture-os/e1-observation-plan@1)"),
)


def e1b_permitted(signoff: dict | None, interaction_config_id: str | None, today: str | None = None) -> tuple[bool, list[str]]:
    """(permitted, reasons). Software block only; it certifies nothing."""
    today = today or _dt.date.today().isoformat()
    if not signoff:
        return False, ["no reviewed E1b gate record"]
    r = []
    if signoff.get("schema") != E1B_SCHEMA:
        r.append("unexpected E1b gate schema")
    if signoff.get("signed_by_human") is not True:
        r.append("E1b gate not signed by a human reviewer")
    rev = signoff.get("reviewer") or {}
    if not rev.get("name") or not rev.get("role"):
        r.append("reviewer name/role missing")
    rep = signoff.get("report_ref") or {}
    if not rep.get("file") or not rep.get("sha256"):
        r.append("review report reference (file + sha256) missing")
    if not interaction_config_id or (signoff.get("scope") or {}).get("interaction_config_id") != interaction_config_id:
        r.append("E1b gate scope does not cover this interaction configuration")
    if not signoff.get("valid_until") or signoff["valid_until"] < today:
        r.append("E1b gate expired or without expiry")
    checks = signoff.get("checks") or {}
    for cid, _ in E1B_CHECKS:
        if (checks.get(cid) or {}).get("status") not in ("pass", "not_applicable") or (
                (checks.get(cid) or {}).get("status") == "not_applicable" and not checks[cid].get("note")):
            r.append(f"E1b check {cid} not passed")
    return (not r), r
