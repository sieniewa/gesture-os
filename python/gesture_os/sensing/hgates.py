"""M12 hardware gate sequence H0-H4 (architect directive M12 §8) and H0 procurement helpers.

The gates are ordered; each needs every earlier gate. Nothing here authorizes anything: it reads records that humans create
(owner decisions, a reviewer's signed sign-off, a registered observation plan) and reports which gate is the first blocker.

  H0 procurement readiness   loan inquiry, written quotes, exact revision, owner cost review, safety-review pathway
  H1 phantom bench           separate owner acquisition authorization; T1-T14 at 12/16 ch x 1/2 kHz; timing steps 1-8;
                             raw timing and logs kept
  H2 electrical safety       independent reviewer sign-off incl. the patient-isolation assessment (S12.1), pre-wear
                             verification, REF/BIAS decided, signed configuration, owner body-contact authorization
                             (`safety_gate.wear_permitted`)
  H3 human E1a               only after H2; commands disabled
  H4 E1b shadow              registered continuous periods, default-deny; EXTERNAL ACTIONS need a further reviewed gate
                             (`safeguards.e1b_permitted`), which is not part of H4

A bench pass (H1) never opens H2: the wear gate does not read bench results at all.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import safety_gate as SG

ROOT = Path(__file__).resolve().parents[3]
H0_STATUS = ROOT / "research/m12/h0_procurement_status.json"
GATES = ROOT / "research/m12/hardware_gates.json"
PURCHASE = ROOT / "research/m11b/b1min_purchase_request_final.json"
CLOSED_H0 = ("CLOSED", "DOCUMENTED_FROM_SOURCE")


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def h0_status(status: dict | None = None) -> dict:
    """H0 passes only when every checklist item is CLOSED (or documented from source where the bench is the verifier) AND
    the owner has approved the cost; requests still in DRAFT keep their items open."""
    s = status or load(H0_STATUS)
    open_items = [c["id"] for c in s["checklist"] if c["state"] not in CLOSED_H0]
    drafts = [r["id"] for r in s["requests"] if r["state"] == "DRAFT"]
    sent = [r["id"] for r in s["requests"] if r["state"] == "SENT"]
    return {"pass": not open_items, "open": open_items, "requests_draft": drafts, "requests_sent": sent,
            "requests_answered": [r["id"] for r in s["requests"] if r.get("response")]}


def budget_scenarios(purchase: dict | None = None, contingency: float | None = None) -> dict:
    """Expected purchase ranges (listing/estimate prices) when owned or borrowed equipment replaces items. The approved cap
    stays the owner's not-to-exceed (1,600 USD incl. shipping and taxes); a scenario only lowers the expected spend."""
    P = purchase or load(PURCHASE)
    c = P["totals"]["contingency_fraction"] if contingency is None else contingency
    req = {i["id"]: i for i in P["items"] if i["required"]}
    scen = {
        "S0_buy_all_required": [],
        "S1_owner_has_pi_storage_power": ["rpi4", "storage", "power_banks", "usb_cable"],
        "S2_S1_plus_borrowed_instruments": ["rpi4", "storage", "power_banks", "usb_cable", "signal_source", "logic_analyser"],
    }
    out = {}
    for k, drop in scen.items():
        items = [i for i in req.values() if i["id"] not in drop]
        lo = sum(i["price"]["low"] for i in items)                # prices are line totals (e.g. the pair of power banks)
        hi = sum(i["price"]["high"] for i in items)
        out[k] = {"replaced": drop, "items": [i["id"] for i in items], "low_usd": lo, "high_usd": hi,
                  "high_with_contingency_usd": math.ceil(hi * (1 + c) / 100.0) * 100,
                  "within_nte": math.ceil(hi * (1 + c) / 100.0) * 100 <= P["totals"]["not_to_exceed"]}
    out["S3_full_research_system_loan"] = {"replaced": "all B1 items for the bench stage (loan route L1)", "low_usd": 0, "high_usd": 0,
                                           "note": "defers the B1 purchase; PiEEG-specific caveats C1-C20 stay untested; the same gates apply to the borrowed system"}
    return {"not_to_exceed_usd": P["totals"]["not_to_exceed"], "contingency_fraction": c, "scenarios": out,
            "source": "research/m11b/b1min_purchase_request_final.json (listings and estimates, 2026-12-05); no quotation"}


def sequence_status(state: dict, checklist: dict | None = None) -> dict:
    """state = {"h0": h0 status record | None, "acquisition_authorization": {"by", "date", "ref"} | None,
               "h1_bench": {"all_gates_pass": bool, "timing_sequence_pass": bool, "scope_label": str, "device_config_id": str,
                            "raw_logs_kept": bool} | None,
               "signoff": safety sign-off | None, "today": "YYYY-MM-DD",
               "h3": {"commands_disabled": bool} | None,
               "h4": {"plan_registered_before_data": bool, "default_deny": bool, "dispatcher_mode": str} | None}
    -> per-gate pass/reasons and the first blocker. External actions are never opened here."""
    g = {}
    h0 = h0_status(state.get("h0")) if state.get("h0") is not None else {"pass": False, "open": ["no H0 record"]}
    g["H0"] = {"pass": h0["pass"], "reasons": [f"open: {x}" for x in h0["open"]]}
    a = state.get("acquisition_authorization") or {}
    b = state.get("h1_bench") or {}
    r1 = []
    if not g["H0"]["pass"]:
        r1.append("H0 not passed")
    if not (a.get("by") and a.get("date") and a.get("ref")):
        r1.append("separate owner acquisition authorization missing")
    if not b:
        r1.append("no phantom-bench result")
    else:
        if not b.get("all_gates_pass"):
            r1.append("T1-T14 gates not all passed")
        if not b.get("timing_sequence_pass"):
            r1.append("timing steps 1-8 not all passed")
        if b.get("scope_label") not in ("FULL_12CH", "FULL_16CH"):
            r1.append(f"scope {b.get('scope_label')} does not count towards the 12/16-channel requirement")
        if not b.get("raw_logs_kept"):
            r1.append("raw timing and logs not kept")
    g["H1"] = {"pass": not r1, "reasons": r1}
    ok, why = SG.wear_permitted(state.get("signoff"), b.get("device_config_id", "<none>"), today=state.get("today"), checklist=checklist)
    r2 = ([] if g["H1"]["pass"] else ["H1 not passed"]) + ([] if ok else why)
    g["H2"] = {"pass": not r2, "reasons": r2, "wear_permitted": ok}
    h3 = state.get("h3") or {}
    r3 = ([] if g["H2"]["pass"] else ["H2 not passed"]) + ([] if h3.get("commands_disabled") is True else ["commands not disabled"])
    g["H3"] = {"pass": not r3, "reasons": r3}
    h4 = state.get("h4") or {}
    r4 = [] if g["H3"]["pass"] else ["H3 not passed"]
    if not h4.get("plan_registered_before_data"):
        r4.append("observation plan not registered before data collection")
    if h4.get("default_deny") is not True:
        r4.append("default-deny not active")
    if h4.get("dispatcher_mode") not in ("disabled", "dry_run"):
        r4.append("dispatcher must be disabled or dry_run in E1b shadow")
    g["H4"] = {"pass": not r4, "reasons": r4}
    first = next((k for k in ("H0", "H1", "H2", "H3", "H4") if not g[k]["pass"]), None)
    return {"gates": g, "first_blocker": first,
            "external_actions": {"permitted": False, "why": "need a further reviewed gate (safeguards.e1b_permitted); not part of H0-H4"}}
