"""Software wear gate (M10): body-contact recording is refused unless a human, independent, qualified reviewer's signed
sign-off covers the exact device configuration AND the project owner has separately authorised body contact.

This module does not and cannot certify anything. It only blocks software paths (e.g. SessionRecorder with
contact='body') when the paperwork that the M10 directive requires is missing or does not match.
"""
from __future__ import annotations
import datetime as _dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CHECKLIST = ROOT / "research" / "m10" / "safety_checklist.json"
ADDENDA = (ROOT / "research" / "m11" / "safety_checklist_addendum.json",   # M11 section 3: configuration-specific items
           ROOT / "research" / "m12" / "safety_checklist_addendum.json")   # M12: independent patient-isolation assessment
PASSING = ("pass", "not_applicable")


def load_checklist(path: Path = CHECKLIST, addenda: tuple = ADDENDA) -> dict:
    """The M10 checklist plus every addendum (their items are required by wear_permitted too)."""
    ck = json.loads(Path(path).read_text())
    for a in addenda:
        add = json.loads(Path(a).read_text())
        ck["areas"] = {**ck["areas"], **add["areas"]}
        ck["items"] = ck["items"] + add["items"]
        ck.setdefault("addenda", []).append(add["schema"])
    return ck


def wear_permitted(signoff: dict | None, device_config_id: str, today: str | None = None,
                   checklist: dict | None = None) -> tuple[bool, list[str]]:
    """(permitted, reasons). Every checklist item must be 'pass' or 'not_applicable' (with a note) in the sign-off."""
    checklist = checklist or load_checklist()
    today = today or _dt.date.today().isoformat()
    if not signoff:
        return False, ["no safety sign-off record"]
    r = []
    rev = signoff.get("reviewer") or {}
    for k in ("name", "organisation", "qualification", "independence_statement"):
        if not rev.get(k):
            r.append(f"reviewer.{k} missing")
    if signoff.get("signed_by_human") is not True:
        r.append("sign-off is not signed by a human reviewer")
    rep = signoff.get("report_ref") or {}
    if not rep.get("file") or not rep.get("sha256"):
        r.append("signed report reference (file + sha256) missing")
    if (signoff.get("scope") or {}).get("device_config_id") != device_config_id:
        r.append("sign-off scope does not cover this device configuration")
    if not signoff.get("valid_until") or signoff["valid_until"] < today:
        r.append("sign-off expired or without expiry")
    items = signoff.get("items") or {}
    for it in checklist["items"]:
        res = items.get(it["id"]) or {}
        if res.get("status") not in PASSING:
            r.append(f"checklist item {it['id']} not passed")
        elif res["status"] == "not_applicable" and not res.get("note"):
            r.append(f"checklist item {it['id']} marked not_applicable without justification")
    auth = signoff.get("body_contact_authorization") or {}
    if not auth.get("by") or not auth.get("date") or not auth.get("ref"):
        r.append("separate body-contact authorization from the project owner missing")
    return (not r), r
