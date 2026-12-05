"""M12 H0 procurement status, budget scenarios, H0-H4 gate sequence and the bench/wear separation."""
import copy
import json
from pathlib import Path

from gesture_os.sensing import hgates as H
from gesture_os.sensing import safety_gate as SG

ROOT = Path(__file__).resolve().parents[2]


def test_h0_record_has_no_sent_request_and_is_open():
    s = H.load(H.H0_STATUS)
    assert all(r["state"] == "DRAFT" and r["sent_on"] is None and r["response"] is None for r in s["requests"])
    st = H.h0_status(s)
    assert not st["pass"] and st["requests_sent"] == [] and len(st["requests_draft"]) == 4
    assert {"H0.loan", "H0.quotes", "H0.revision", "H0.reviewer_pathway", "H0.owner_cost_review", "H0.logic_analyser"} <= set(st["open"])
    assert s["candidate"]["not_to_exceed_usd"] == 1600 and "subject to owner approval" in s["candidate"]["status"]
    assert any("not human-use approval" in x for x in s["statements"])
    assert any("no specific item" in x for x in s["statements"])


def test_h0_only_passes_when_every_item_closes_and_sent_is_tracked_separately():
    s = copy.deepcopy(H.load(H.H0_STATUS))
    s["requests"][0].update(state="SENT", sent_on="2026-12-10", channel="email")
    st = H.h0_status(s)
    assert st["requests_sent"] == ["R1-loan"] and not st["pass"]          # sending a request closes nothing by itself
    for c in s["checklist"]:
        c["state"] = "CLOSED"
    assert H.h0_status(s)["pass"]


def test_budget_scenarios_reproduce_the_m11b_totals_and_stay_under_the_cap():
    b = H.budget_scenarios()
    s0 = b["scenarios"]["S0_buy_all_required"]
    P = H.load(H.PURCHASE)
    assert (s0["low_usd"], s0["high_usd"]) == (P["totals"]["required"]["low"], P["totals"]["required"]["high"])
    assert s0["high_with_contingency_usd"] == P["totals"]["not_to_exceed"] == b["not_to_exceed_usd"] == 1600
    s1, s2 = b["scenarios"]["S1_owner_has_pi_storage_power"], b["scenarios"]["S2_S1_plus_borrowed_instruments"]
    assert (s1["low_usd"], s1["high_usd"], s2["low_usd"], s2["high_usd"]) == (560, 960, 520, 665)
    assert all(v.get("within_nte", True) for v in b["scenarios"].values())
    doc = (ROOT / "docs/m12/procurement-status.md").read_text()
    for t in ("710–1,250", "560–960", "520–665", "| 1,600 |", "| 1,200 |", "| 900 |"):
        assert t in doc


def full_state():
    ck = SG.load_checklist()
    signoff = {"reviewer": {"name": "<reviewer>", "organisation": "<org>", "qualification": "<q>", "independence_statement": "<s>"},
               "signed_by_human": True, "report_ref": {"file": "report.pdf", "sha256": "0" * 64}, "valid_until": "2099-01-01",
               "scope": {"device_config_id": "B1-r0"}, "items": {i["id"]: {"status": "pass"} for i in ck["items"]},
               "body_contact_authorization": {"by": "<owner>", "date": "2027-01-11", "ref": "<ref>"}}
    h0 = copy.deepcopy(H.load(H.H0_STATUS))
    for c in h0["checklist"]:
        c["state"] = "CLOSED"
    return {"h0": h0, "acquisition_authorization": {"by": "<owner>", "date": "2027-01-01", "ref": "<ref>"},
            "h1_bench": {"all_gates_pass": True, "timing_sequence_pass": True, "scope_label": "FULL_16CH", "device_config_id": "B1-r0",
                         "raw_logs_kept": True},
            "signoff": signoff, "today": "2027-02-01", "h3": {"commands_disabled": True},
            "h4": {"plan_registered_before_data": True, "default_deny": True, "dispatcher_mode": "dry_run"}}


def test_gate_sequence_today_blocks_at_h0_and_never_opens_external_actions():
    r = H.sequence_status({"h0": H.load(H.H0_STATUS)})
    assert r["first_blocker"] == "H0" and not any(g["pass"] for g in r["gates"].values())
    assert r["external_actions"]["permitted"] is False
    full = H.sequence_status(full_state())
    assert full["first_blocker"] is None and full["external_actions"]["permitted"] is False


def test_bench_pass_never_grants_wear_and_reduced_scope_never_counts():
    st = full_state()
    st["signoff"] = None                                                   # a perfect bench, no reviewer sign-off
    r = H.sequence_status(st)
    assert r["gates"]["H1"]["pass"] and not r["gates"]["H2"]["pass"] and r["first_blocker"] == "H2"
    assert "no safety sign-off record" in r["gates"]["H2"]["reasons"]
    st = full_state()
    del st["signoff"]["items"]["S12.1"]                                    # patient-isolation assessment not closed
    r = H.sequence_status(st)
    assert not r["gates"]["H2"]["pass"] and "checklist item S12.1 not passed" in r["gates"]["H2"]["reasons"]
    st = full_state()
    st["h1_bench"]["scope_label"] = "REDUCED_SCOPE_8CH"
    r = H.sequence_status(st)
    assert not r["gates"]["H1"]["pass"] and any("does not count" in x for x in r["gates"]["H1"]["reasons"])
    st = full_state()
    st["acquisition_authorization"] = None                                 # H0 passing is not an acquisition authorization
    assert H.sequence_status(st)["first_blocker"] == "H1"


def test_h3_h4_need_disabled_commands_and_default_deny():
    st = full_state()
    st["h3"]["commands_disabled"] = False
    assert H.sequence_status(st)["first_blocker"] == "H3"
    st = full_state()
    st["h4"]["dispatcher_mode"] = "enabled"
    r = H.sequence_status(st)
    assert r["first_blocker"] == "H4" and any("dispatcher" in x for x in r["gates"]["H4"]["reasons"])


def test_m12_safety_addendum_is_open_preparation_only():
    a = json.loads((ROOT / "research/m12/safety_checklist_addendum.json").read_text())
    assert [i["id"] for i in a["items"]] == ["S12.1", "S12.2", "S12.3", "S12.4"]
    assert "patient isolation" in a["items"][0]["check"] and "not human-use approval" in a["items"][3]["check"]
    assert "nothing here is a certification" in a["status"].lower()
    ck = SG.load_checklist()
    assert {"S12.1", "S12.2", "S12.3", "S12.4"} <= {i["id"] for i in ck["items"]}
    g = json.loads((ROOT / "research/m12/hardware_gates.json").read_text())
    assert [x["id"] for x in g["gates"]] == ["H0", "H1", "H2", "H3", "H4"] and g["current"]["external_actions"] == "NO-GO"


def test_request_drafts_are_marked_unsent_and_carry_the_sync_questions():
    t = (ROOT / "docs/m12/requests.md").read_text()
    assert "State of every request below: DRAFT" in t and "nothing has been sent" in t.lower()
    for q in ("CLK_EN", "CLKSEL", "START pin", "Schematic", "test points", "no patient isolation"):
        assert q in t
