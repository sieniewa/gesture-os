"""M11b statistical plan revision 3 (directive §2, §6): primary posture x strategy A1 claim vs secondary subgroup consistency,
pre-registered A2 background categories, post-re-donning lower-bound rule, EXTENDED_CALIBRATION classes. Synthetic logs only."""
import json
import sys
from pathlib import Path

import pytest

from gesture_os.sensing.calibration import calibration_class, interaction_mode_after_calibration, recognition_status
from gesture_os.sensing.gates_v2 import evaluate_v2, sha256_bytes

ROOT = Path(__file__).resolve().parents[2]
PLAN3 = json.loads((ROOT / "research/m11b/e1_statistical_plan.json").read_text())
REG = "2027-01-10T09:00:00Z"
CATS = ["rest", "walking", "typing", "carrying_objects", "deliberate_unrelated_gestures", "transitions"]


def obs3(attempts=92, rule="each_cell", cats=CATS, hours=6.0):
    blocks = [{"block_id": f"{p}-{g}-{po}-{st}", "participant": p, "gesture": g, "posture": po, "strategy": st, "session": "S1",
               "background": "rest" if po == "seated" else "walking", "movement": "static" if po == "seated" else "arm_swing",
               "planned_attempts": attempts}
              for p in ("DEV01", "DEV02") for g in ("hand_open", "double_tap") for po in ("seated", "standing") for st in ("A", "B")]
    periods = [{"period_id": f"{p}-{c}", "participant": p, "category": c, "condition": c, "planned_hours": hours} for p in ("DEV01", "DEV02") for c in cats]
    return {"schema": "gesture-os/e1-observation-plan@1", "plan_id": "R3", "registered_at_utc": REG, "registered_by": "test fixture",
            "interaction_config_id": "cfg-3", "activation_blocks": blocks, "monitoring_periods": periods,
            "a1_primary": {"acceptance_strategy": "A", "postures": ["seated", "standing"], "strategies": ["A", "B"], "rule": rule,
                           "min_cell_point_estimate": 0.99},
            "a2_background_categories": list(cats)}


def results3(o, misses=None, events=None, shadow=None, latency=0.4):
    misses, events, shadow = misses or {}, events or {}, shadow or {}
    P = {}
    for b in o["activation_blocks"]:
        P.setdefault(b["participant"], {"activation_blocks": [], "monitoring_periods": []})["activation_blocks"].append(
            {**{k: b[k] for k in ("block_id", "gesture", "posture", "strategy")}, "started_utc": "2027-01-11T10:00:00Z",
             "attempts": b["planned_attempts"], "detected": b["planned_attempts"] - misses.get(b["block_id"], 0), "completed": True,
             "stop_reason": "planned_end", "detection_latency_s": [latency] * 3})
    for m in o["monitoring_periods"]:
        P[m["participant"]]["monitoring_periods"].append(
            {"period_id": m["period_id"], "category": m["category"], "condition": m["condition"], "started_utc": "2027-01-12T08:00:00Z",
             "monitored_hours": m["planned_hours"], "completed": True, "stop_reason": "planned_end",
             "shadow_actions": 50, "shadow_unintended": shadow.get(m["period_id"], 0),
             "executed_actions": 50, "executed_unintended": events.get(m["period_id"], 0)})
    for d in P.values():
        d["latency"] = {"action_s": [0.05] * 60, "feedback_s": [0.08] * 200}
        d["safe_stop"] = {"measured_at": "receiver", "events_s": [0.04] * 20}
        d["recognition"] = {"within_session": {"trials": 64, "correct": 64}, "after_recalibration": {"trials": 40, "correct": 40}}
        d["recalibration"] = {"duration_s": [48.0], "session_type": ["E1a"]}
    return {"schema": "gesture-os/e1-results@2", "vocabulary": list("abcdef"), "interaction_config_id": "cfg-3",
            "observation_plan": {"plan_id": o["plan_id"], "sha256": ""},
            "dispatcher": {"mode": "enabled", "e1b_gate_ref": {"file": "e1b.pdf", "sha256": "ab" * 32}}, "participants": P}


def run(o, res):
    b = json.dumps(o).encode()
    res["observation_plan"]["sha256"] = sha256_bytes(b)
    rep = evaluate_v2(PLAN3, o, b, res)
    return rep, {g["id"]: g for g in rep["gates"]}


def test_plan_revision_3_contents():
    assert PLAN3["revision"] == 3 and PLAN3["confidence"] == 0.95
    assert PLAN3["gates"]["A2-accidental-actions"]["required_background_categories"] == CATS
    assert PLAN3["gates"]["P2-after-redonning"]["min_trials_per_participant"] == 36
    assert PLAN3["gates"]["P3-recalibration-time"]["extended_allowed_for"] == ["E1a", "E1b_diagnostic"]
    assert "posture x strategy" in PLAN3["gates"]["A1-activation"]["primary_claim"]["stratification"]
    assert PLAN3["gates"]["A1-activation"]["secondary_consistency"]["rule"].count("NO per-stratum sample size") == 1


def test_a1_primary_each_cell_and_secondary_needs_no_sample_size():
    o = obs3()                                         # 4 blocks x 92 = 368 per posture x strategy cell
    rep, g = run(o, results3(o))
    a1 = g["A1-activation"]
    assert rep["schema"] == "gesture-os/e1-gate-report@4" and a1["demonstrated"], a1["not_demonstrated_reasons"]
    assert a1["primary"]["cells"]["seated | A"]["n"] == 368 and a1["primary"]["zero_miss_attempts_per_cell"] == 368
    # secondary strata have far fewer attempts per level (e.g. gesture x 736) and never demand a sample size
    assert set(a1["secondary"]["strata"]) == {"participant", "gesture", "session", "background", "movement"}
    assert not a1["review_required"]
    assert a1["secondary"]["detection_latency_s"]["per_strategy"]["A"]["p50"] == pytest.approx(0.4)


def test_a1_unregistered_primary_and_failing_cell():
    o = obs3(); o.pop("a1_primary")
    _, g = run(o, results3(o))
    assert any("not pre-registered" in r for r in g["A1-activation"]["not_demonstrated_reasons"])
    o = obs3()
    _, g = run(o, results3(o, misses={"DEV01-hand_open-standing-A": 1}))
    a1 = g["A1-activation"]
    assert not a1["demonstrated"] and a1["primary"]["per_strategy"]["A"]["failing_cells"] == ["standing | A"]
    assert a1["primary"]["per_strategy"]["B"]["demonstrated"]
    # a miss in a COMPARISON strategy never blocks the acceptance strategy
    _, g = run(o, results3(o, misses={"DEV01-hand_open-standing-B": 1}))
    assert g["A1-activation"]["demonstrated"] and not g["A1-activation"]["primary"]["per_strategy"]["B"]["demonstrated"]


def test_a1_pooled_rule_and_secondary_flag_requires_review_without_changing_verdict():
    o = obs3(attempts=200, rule="pooled_with_cell_point_estimates")
    res = results3(o, misses={"DEV02-double_tap-seated-A": 3})      # seated|A 797/800 = 0.996 >= 0.99; pooled A 1597/1600
    _, g = run(o, res)
    a1 = g["A1-activation"]
    assert a1["primary"]["per_strategy"]["A"]["pooled"]["demonstrated"] and a1["demonstrated"]
    o2 = obs3(attempts=200, rule="pooled_with_cell_point_estimates")
    o2["a1_secondary"] = {"flag_point_estimate": 0.999}
    _, g = run(o2, results3(o2, misses={"DEV02-double_tap-seated-A": 3}))
    a1 = g["A1-activation"]
    assert a1["demonstrated"] and a1["review_required"] and "DEV02" in a1["secondary"]["flags"]["participant"]


def test_a1_block_outside_registered_cells_blocks():
    o = obs3()
    o["activation_blocks"].append({"block_id": "X", "participant": "DEV01", "gesture": "hand_open", "posture": "lying", "strategy": "A",
                                   "session": "S1", "background": "rest", "movement": "static", "planned_attempts": 10})
    _, g = run(o, results3(o))
    assert any("outside a1_primary" in r for r in g["A1-activation"]["not_demonstrated_reasons"])


def test_a2_categories_preregistered_per_category_tables_and_review():
    o = obs3(hours=4.0)                               # 2 participants x 6 categories x 4 h = 48 h, 0 events
    _, g = run(o, results3(o))
    a2 = g["A2-accidental-actions"]
    assert a2["demonstrated"] and not a2["review_required"]
    T = a2["background_categories"]["per_category"]
    assert set(T) == set(CATS) and T["typing"]["hours"] == 8.0 and set(T["typing"]["participants"]) == {"DEV01", "DEV02"}
    # missing a required category
    o = obs3(cats=CATS[:-1])
    _, g = run(o, results3(o))
    assert any("required background categories not pre-registered" in r for r in g["A2-accidental-actions"]["not_demonstrated_reasons"])
    # no registration at all
    o = obs3(); o.pop("a2_background_categories")
    _, g = run(o, results3(o))
    assert not g["A2-accidental-actions"]["demonstrated"]
    # a category with a high actual point estimate requires review; shadow is tabulated separately
    o = obs3(hours=40.0)
    _, g = run(o, results3(o, events={"DEV01-carrying_objects": 12}, shadow={"DEV02-transitions": 11}))
    a2 = g["A2-accidental-actions"]
    bc = a2["background_categories"]
    assert bc["categories_with_actual_point_estimate_above_target"] == ["carrying_objects"] and a2["review_required"]
    assert bc["categories_with_shadow_point_estimate_above_target"] == ["transitions"]
    assert bc["per_category"]["transitions"]["actual"]["events"] == 0 and bc["per_category"]["transitions"]["shadow"]["events"] == 11


def test_a2_period_with_unregistered_category():
    o = obs3()
    o["monitoring_periods"][0]["category"] = "gardening"
    _, g = run(o, results3(o))
    assert any("without a registered background category" in r for r in g["A2-accidental-actions"]["not_demonstrated_reasons"])


def test_p2_lower_bound_rule_and_p3_classes():
    o = obs3()
    res = results3(o)
    res["participants"]["DEV01"]["recognition"]["after_recalibration"] = {"trials": 32, "correct": 32}
    res["participants"]["DEV02"]["recognition"]["after_recalibration"] = {"trials": 40, "correct": 40}
    res["participants"]["DEV01"]["recalibration"] = {"duration_s": [63.0, 70.0], "session_type": ["E1a", "E1a"]}
    res["participants"]["DEV02"]["recalibration"] = {"duration_s": [62.0, 50.0], "session_type": ["E1b_acceptance", "E1b"]}
    _, g = run(o, res)
    p2 = g["P2-after-redonning"]
    assert p2["status"] == {"DEV01": "POINT_ESTIMATE_ONLY", "DEV02": "DEMONSTRATED"} and not p2["demonstrated"]
    assert p2["insufficient_trials_by_design"] == ["DEV01"] and p2["mode_after_calibration"]["DEV01"] == "shadow"
    p3 = g["P3-recalibration-time"]
    assert p3["class_counts"] == {"QUICK": 1, "EXTENDED_CALIBRATION": 2, "NOT_APPROVED": 1} and not p3["demonstrated"]
    assert [e["participant"] for e in p3["extended_outside_permitted_sessions"]] == ["DEV02"]
    assert p3["not_approved"][0]["value_s"] == 70.0


def test_calibration_helpers_lower_bound_and_default_deny():
    assert recognition_status(32, 32)["status"] == "POINT_ESTIMATE_ONLY"
    assert recognition_status(36, 36)["status"] == "DEMONSTRATED"
    assert recognition_status(28, 32)["status"] == "BELOW_TARGET" and recognition_status(0, 0)["status"] == "NO_DATA"
    assert recognition_status(0, 0)["trials_needed_given_failures"] == 36
    ok = recognition_status(60, 60)
    assert interaction_mode_after_calibration(ok, 58.0, False)["mode"] == "eligible_for_e1b_gate"
    assert interaction_mode_after_calibration(ok, 65.0, False)["calibration_class"] == "EXTENDED_CALIBRATION"
    for args in ((recognition_status(32, 32), 50.0, False), (ok, None, False), (ok, 66.0, False), (ok, 50.0, None), (ok, 50.0, True), (None, 50.0, False)):
        m = interaction_mode_after_calibration(*args)
        assert m["mode"] == "shadow" and m["reasons"]
    assert calibration_class(65.4) == "EXTENDED_CALIBRATION" and calibration_class(65.5) == "NOT_APPROVED"


def test_stored_redonning_analysis_reproduces_m11_and_report(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "python/tools"))
    import m11b_redonning_calibration as M
    o = json.loads(M.OUT.read_text())
    assert o["m11_reproduction"] and all(c["match"] for c in o["m11_reproduction"])
    assert o["summary"]["any_config_demonstrated"] == 0 and o["design"]["min_trials_zero_errors"] == 36
    assert o["summary"]["shadow"] == o["summary"]["primary_participant_sessions"] == 40
    assert M.n_for_power(0.99) == o["design"]["n_for_80pct_power"]["0.99"]
    monkeypatch.setattr(M, "REPORT", tmp_path / "r.md")
    M.report(o)
    assert (tmp_path / "r.md").read_text() == (ROOT / "docs/reports/m11b-redonning-calibration.md").read_text()
