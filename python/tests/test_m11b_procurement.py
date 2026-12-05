"""M11b final B1-min purchase request: computed totals, not-to-exceed rule, loan-first sequence, statements."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQ = json.loads((ROOT / "research/m11b/b1min_purchase_request_final.json").read_text())


def test_totals_and_not_to_exceed_are_computed_from_items():
    req = [i for i in REQ["items"] if i["required"]]
    lo, hi = sum(i["price"]["low"] for i in req), sum(i["price"]["high"] for i in req)
    t = REQ["totals"]
    assert (lo, hi) == (t["required"]["low"], t["required"]["high"]) == (710, 1250)
    assert t["not_to_exceed"] == math.ceil(hi * (1 + t["contingency_fraction"]) / 100) * 100 == 1600
    assert t["optional_high"] == sum(i["price"]["high"] for i in REQ["items"] if not i["required"])


def test_logic_analyser_for_bg14f_and_two_tone_source():
    ids = {i["id"]: i for i in REQ["items"]}
    assert ids["logic_analyser"]["required"] and "BG14f" in ids["logic_analyser"]["decision"]
    assert "two-tone" in ids["signal_source"]["item"]
    assert ids["pieeg16"]["price"]["low"] == 450 and "UNVERIFIED" in ids["pieeg16"]["price"]["note"]


def test_status_sequence_and_statements():
    assert "not sent" in REQ["status"].lower() and "nothing purchased" in REQ["status"].lower()
    assert REQ["sequence"][0]["action"].startswith("university equipment loan") and all(s["owner_action"] for s in REQ["sequence"])
    st = {p["id"]: p["status"] for p in REQ["pre_payment_checklist"]}
    assert st["PP1"] == "PARTIAL" and st["PP2"] == "OPEN" and st["PP6"] == "OPEN"
    joined = " ".join(REQ["statements"])
    assert "not acquisition verification" in joined and "qualified independent reviewer" in joined and "CANDIDATE" in joined
    assert (ROOT / "docs/m11b/b1-min-purchase-request-final.md").exists()      # referenced by docs/m11b/timing-spec.md
