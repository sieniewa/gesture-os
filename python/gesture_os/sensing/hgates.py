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

M13 outreach record (`research/m13/outreach_status.json`, schema h0-procurement-status@2): every request moves
DRAFT -> SENT -> REPLIED -> VERIFIED, and each state needs its own evidence (`validate_outreach`). An entry whose evidence
is incomplete is reported as an error and counted at the last state its evidence supports, so a request is never counted
as sent without a recorded sending. Final cost exists only from VERIFIED written quotes (`confirmed_cost`).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import safety_gate as SG

ROOT = Path(__file__).resolve().parents[3]
H0_STATUS = ROOT / "research/m12/h0_procurement_status.json"          # M12 record (history; schema @1)
OUTREACH_STATUS = ROOT / "research/m13/outreach_status.json"          # current record (schema @2)
OUTREACH_STATES = ("DRAFT", "SENT", "REPLIED", "VERIFIED")
EVIDENCE_KINDS = ("saved_copy_sha256", "owner_statement")
GATES = ROOT / "research/m12/hardware_gates.json"
PURCHASE = ROOT / "research/m11b/b1min_purchase_request_final.json"
CLOSED_H0 = ("CLOSED", "DOCUMENTED_FROM_SOURCE")


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def _evidence_ok(ev) -> str | None:
    if not isinstance(ev, dict) or ev.get("kind") not in EVIDENCE_KINDS:
        return f"evidence kind must be one of {EVIDENCE_KINDS}"
    if ev["kind"] == "saved_copy_sha256" and not (isinstance(ev.get("sha256"), str) and len(ev["sha256"]) == 64 and ev.get("ref")):
        return "saved_copy_sha256 evidence needs a private ref and a 64-hex sha256"
    if ev["kind"] == "owner_statement" and not (ev.get("statement_on") and ev.get("ref")):
        return "owner_statement evidence needs statement_on and ref (where the statement was made)"
    return None


def validate_outreach(r: dict) -> tuple[str, list[str]]:
    """-> (supported_state, errors). The supported state is the furthest state whose evidence is complete; a claimed state
    beyond it is an error and is NOT counted."""
    errs, claimed = [], r.get("state")
    if claimed not in OUTREACH_STATES:
        return "DRAFT", [f"{r.get('id')}: unknown state {claimed!r}"]
    supported = "DRAFT"
    sent, reply, ver = r.get("sent"), r.get("reply"), r.get("verified")
    if claimed == "DRAFT":
        if sent or reply or ver:
            errs.append(f"{r['id']}: DRAFT must not carry sent/reply/verified records")
        return "DRAFT", errs
    ok = isinstance(sent, dict) and sent.get("on") and sent.get("channel") and sent.get("by")
    why = None if ok else "sent.on, sent.channel and sent.by required"
    why = why or _evidence_ok(sent.get("evidence"))
    if sent and sent.get("by") not in ("owner", "authorized_by_owner"):
        why = why or "sent.by must be 'owner' or 'authorized_by_owner'"
    if sent and sent.get("by") == "authorized_by_owner" and not sent.get("authorization_ref"):
        why = why or "sending on the owner's behalf needs authorization_ref"
    if why:
        return supported, errs + [f"{r['id']}: claimed {claimed} but SENT evidence incomplete ({why})"]
    supported = "SENT"
    if claimed in ("REPLIED", "VERIFIED"):
        ok = isinstance(reply, dict) and reply.get("on") and reply.get("summary")
        why = None if ok else "reply.on and reply.summary required"
        why = why or _evidence_ok(reply.get("evidence"))
        if not why and str(reply["on"]) < str(sent["on"]):
            why = "reply.on is before sent.on"
        if why:
            return supported, errs + [f"{r['id']}: claimed {claimed} but REPLIED evidence incomplete ({why})"]
        supported = "REPLIED"
    if claimed == "VERIFIED":
        ok = isinstance(ver, dict) and ver.get("on") and ver.get("by") and ver.get("items")
        if not ok:
            return supported, errs + [f"{r['id']}: claimed VERIFIED but verified.on/by/items missing"]
        supported = "VERIFIED"
    return supported, errs


def confirmed_cost(status: dict) -> dict:
    """Itemized total from VERIFIED written quotes only; listings and estimates never count."""
    q = [x for x in status.get("quotes", []) if x.get("state") == "VERIFIED" and x.get("written") is True]
    if not q:
        return {"confirmed": False, "total_usd": None, "why": "no verified written quote"}
    tot = sum(float(x["total_usd_incl_shipping_taxes"]) for x in q)
    cap = status.get("candidate", {}).get("proposed_ceiling_usd")
    return {"confirmed": True, "total_usd": tot, "quotes": [x.get("id") for x in q], "within_proposed_ceiling": cap is None or tot <= cap,
            "note": "a confirmed total is not an authorization to pay"}


def h0_status(status: dict | None = None) -> dict:
    """H0 passes only when every checklist item is CLOSED (or documented from source where the bench is the verifier) AND
    the owner has approved the cost; requests still in DRAFT keep their items open."""
    s = status or load(OUTREACH_STATUS)
    if s.get("schema", "").endswith("@2"):
        per, errors = {}, []
        for r in s["requests"]:
            st, e = validate_outreach(r)
            per[r["id"]] = st; errors += e
        open_items = [c["id"] for c in s["checklist"] if c["state"] not in CLOSED_H0]
        for c in s["checklist"]:
            if c["state"] in CLOSED_H0 and any(dep in open_items for dep in c.get("depends_on", [])):
                errors.append(f"{c['id']} closed while its prerequisite {c['depends_on']} is open")
        return {"pass": not open_items and not errors, "open": open_items, "record_errors": errors, "states": per,
                "requests_draft": [k for k, v in per.items() if v == "DRAFT"],
                "requests_sent": [k for k, v in per.items() if v in ("SENT", "REPLIED", "VERIFIED")],
                "requests_answered": [k for k, v in per.items() if v in ("REPLIED", "VERIFIED")],
                "requests_verified": [k for k, v in per.items() if v == "VERIFIED"],
                "confirmed_cost": confirmed_cost(s)}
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
