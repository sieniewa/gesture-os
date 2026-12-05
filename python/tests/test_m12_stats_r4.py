"""M12 statistical plan revision 4 (directive M12 §3-§6): pooled A1 claim under registered posture-balanced sampling with
frozen secondary flags, P2 claim type with clustering and the planning table, strict A6 with the six-event decomposition and
the session-separability gate, one-sided unknown-episode screening (U1) and provisional premature-stop levels (PS1).
Synthetic logs only (R0: software correctness)."""
import copy
import json
from pathlib import Path

import pytest

from gesture_os.sensing.calibration import p2_planning_row
from gesture_os.sensing.gates_v2 import REPORT_SCHEMA_R3, REPORT_SCHEMA_R4, _design_effect, evaluate_v2, sha256_bytes

ROOT = Path(__file__).resolve().parents[2]
PLAN4 = json.loads((ROOT / "research/m12/e1_statistical_plan.json").read_text())
PLAN3 = json.loads((ROOT / "research/m11b/e1_statistical_plan.json").read_text())
REG = "2027-01-10T09:00:00Z"
POSTURES = ["seated_desk", "standing", "arm_raised"]
PARTS = ["DEV01", "DEV02", "DEV03"]


def obs4(attempts=42, weights=None, per_posture=False, strata=None, p2=None, unknown=None, walking_block=None):
    w = weights or {"seated_desk": 1 / 3, "standing": 1 / 3, "arm_raised": 1 - 2 / 3}
    blocks = []
    for p in PARTS:
        for po in POSTURES:
            for st in ("A", "B"):
                bid = f"{p}-{po}-{st}"
                blocks.append({"block_id": bid, "participant": p, "gesture": "hand_open", "posture": po, "strategy": st,
                               "session": "S1", "background": "walking" if bid == walking_block else "rest", "movement": "static",
                               "planned_attempts": attempts})
    return {"schema": "gesture-os/e1-observation-plan@1", "plan_id": "R4", "registered_at_utc": REG, "registered_by": "test fixture",
            "interaction_config_id": "cfg-4", "activation_blocks": blocks, "monitoring_periods": [],
            "a1_primary": {"claim": "pooled", "acceptance_strategy": "A", "postures": list(POSTURES), "posture_weights": w,
                           "gestures": ["hand_open"], "inclusion": "DEV01-DEV03, session S1, every registered block",
                           "success_definition": "detection inside the registered window", "per_posture_claim": per_posture},
            "a1_secondary": {"strata": strata or ["posture", "gesture", "participant", "session", "background", "movement"]},
            "a2_background_categories": [],
            "p2_primary": p2 or {"claim": "participant_specific", "trials_per_participant": 231, "diagnostic_budget": False,
                                 "cluster": "participant_session"},
            "unknown_screening": unknown or {"heldout_categories": ["unk_wave", "unk_point"], "planned_episodes": 299,
                                             "episodes_per_hour_assumed": 100}}


def results4(o, misses=None, outcomes=None, p2_misses=None, a6=None, unknown=None, holds=None):
    misses, outcomes, p2_misses = misses or {}, outcomes or {}, p2_misses or {}
    P = {}
    for b in o["activation_blocks"]:
        rec = {**{k: b[k] for k in ("block_id", "gesture", "posture", "strategy")}, "started_utc": "2027-01-11T10:00:00Z",
               "attempts": b["planned_attempts"], "detected": b["planned_attempts"] - misses.get(b["block_id"], 0), "completed": True,
               "stop_reason": "planned_end", "detection_latency_s": [0.4] * 3}
        if b["block_id"] in outcomes:
            rec["outcomes"] = outcomes[b["block_id"]]
        P.setdefault(b["participant"], {"activation_blocks": [], "monitoring_periods": []})["activation_blocks"].append(rec)
    for pid, d in P.items():
        m1, m2 = p2_misses.get(pid, (0, 0))
        d["latency"] = {"action_s": [0.05] * 60, "feedback_s": [0.08] * 200}
        d["safe_stop"] = copy.deepcopy(a6.get(pid)) if a6 and pid in a6 else {"measured_at": "receiver", "events_s": [0.04] * 20,
                                                                                "detector_separable": True}
        d["recognition"] = {"within_session": {"trials": 64, "correct": 64},
                            "after_recalibration": {"trials": 232, "correct": 232 - m1 - m2, "calibration_trials_disjoint": True,
                                                    "sessions": [{"session": "S2", "trials": 116, "correct": 116 - m1},
                                                                 {"session": "S3", "trials": 116, "correct": 116 - m2}]}}
        d["recalibration"] = {"duration_s": [48.0], "session_type": ["E1a"]}
        d["unknown_episodes"] = (unknown or {}).get(pid, [{"category": "unk_wave", "episodes": 60, "potential_commands": 0},
                                                         {"category": "unk_point", "episodes": 40, "potential_commands": 0}])
        d["hold_control"] = (holds or {}).get(pid, [{"session": "S1", "engaged_minutes": 10.0, "premature_stops": 2,
                                                     "intended_actions": 30, "completed_actions": 30}])
    return {"schema": "gesture-os/e1-results@2", "vocabulary": ["hand_open"], "interaction_config_id": "cfg-4",
            "observation_plan": {"plan_id": o["plan_id"], "sha256": ""}, "dispatcher": {"mode": "dry_run"}, "participants": P}


def run(o, res, plan=PLAN4):
    b = json.dumps(o).encode()
    res["observation_plan"]["sha256"] = sha256_bytes(b)
    rep = evaluate_v2(plan, o, b, res)
    return rep, {g["id"]: g for g in rep["gates"]}


def test_plan_revision_4_contents_and_revision_3_kept():
    assert PLAN4["revision"] == 4 and PLAN4["confidence"] == 0.95 and "revision 3" in PLAN4["revises"]
    assert PLAN3["revision"] == 3                                           # the M11b plan stays unchanged
    G = PLAN4["gates"]
    assert G["P2-after-redonning"]["target"] == 0.90 and G["A6-safe-stop"]["target"] == 0.1
    assert G["A1-activation"]["target"] == 0.99 and G["A1-activation"]["secondary"]["review_below"] == 0.99
    assert G["A1-activation"]["secondary"]["severe_below"] == 0.95 and "pooled" in G["A1-activation"]["primary_claim"]["claim"].lower()
    assert G["U1-unknown-screening"]["target"] == 0.01 and G["U1-unknown-screening"]["governing_requirement_per_hour"] == 0.125
    assert G["PS1-premature-stops"]["levels"] == {"early_diagnostic": 3.0, "e1b_shadow_readiness": 1.0, "long_term": 0.1}
    assert "PROVISIONAL" in G["PS1-premature-stops"]["status"]
    for n, f, pr in G["P2-after-redonning"]["planning"]["rows"]:
        row = p2_planning_row(n, 0.95)
        assert row["max_failures"] == f and round(row["p_demonstrate"], 3) == pr
    assert p2_planning_row(35, 0.95)["max_failures"] is None              # 36 is the zero-failure minimum


def test_all_pass_fixture_and_screening_never_opens_external_actions():
    rep, g = run(obs4(), results4(obs4()))
    assert rep["schema"] == REPORT_SCHEMA_R4 and rep["plan_revision"] == 4 and not rep["integrity_errors"]
    a1 = g["A1-activation"]
    assert a1["demonstrated"] and a1["primary"]["pooled"]["n"] == 378 and a1["primary"]["posture_mix"]["balanced"]
    assert "only the tested mixture" in a1["primary"]["supports"] and a1["per_posture_claim"] is None
    assert a1["comparison_strategies"]["B"]["n"] == 378                              # comparison strategy reported, no claim
    assert not a1["review_required"] and not a1["severe_engineering_concern"]
    assert g["P2-after-redonning"]["status"] == "DEMONSTRATED" and g["P2-after-redonning"]["demonstrated"]
    assert g["A6-safe-stop"]["demonstrated"] and "DIAGNOSTIC" in g["A6-safe-stop"]["distribution_label"]
    u1 = g["U1-unknown-screening"]
    assert u1["demonstrated"] and u1["episodes"] == 300 and u1["upper_one_sided_95"] <= 0.01
    assert u1["sufficient_for_external_actions"] is False and "SCREENING ONLY" in u1["label"]
    assert u1["hourly_conversion"]["times_over_limit_at_upper"] > 7                  # 100 episodes/h x ~1 % >> 1 per 8 h
    ps = g["PS1-premature-stops"]
    assert ps["demonstrated"] and ps["strictest_level_met"] == "e1b_shadow_readiness"
    assert not ps["levels"]["long_term"]["met_by_upper_bound"] and ps["intended_action_completion"]["value"] == 1.0
    assert rep["external_actions_permitted"] is False and set(rep["screening_and_provisional"]) == {"U1-unknown-screening", "PS1-premature-stops"}
    assert "U1-unknown-screening" not in rep["approved_gates_demonstrated"]


def test_a1_requires_full_preregistration_and_balanced_sampling():
    o = obs4(); del o["a1_primary"]["success_definition"]
    _, g = run(o, results4(o))
    assert not g["A1-activation"]["demonstrated"] and any("not fully pre-registered" in r for r in g["A1-activation"]["not_demonstrated_reasons"])
    o = obs4(); o["a1_primary"]["claim"] = "each_cell"
    _, g = run(o, results4(o))
    assert not g["A1-activation"]["demonstrated"]
    o = obs4(weights={"seated_desk": 0.5, "standing": 0.25, "arm_raised": 0.25})       # plan blocks are equal: mix != weights
    _, g = run(o, results4(o))
    a1 = g["A1-activation"]
    assert not a1["demonstrated"] and not a1["primary"]["posture_mix"]["balanced"]
    assert any("posture_weights" in r for r in a1["not_demonstrated_reasons"])
    o = obs4(); o["a1_primary"]["posture_weights"] = {"seated_desk": 0.5, "standing": 0.5}
    _, g = run(o, results4(o))
    assert any("do not match the registered postures" in r for r in g["A1-activation"]["not_demonstrated_reasons"])


def test_a1_secondary_strata_must_be_registered_and_frozen():
    o = obs4(strata=["posture", "weather"])
    _, g = run(o, results4(o))
    assert not g["A1-activation"]["demonstrated"] and any("weather" in r for r in g["A1-activation"]["not_demonstrated_reasons"])
    o = obs4()
    rep, g = run(o, results4(o))
    frozen = g["A1-activation"]["secondary"]["subgroup_definitions_frozen_by"]
    assert frozen["observation_plan_sha256"] == sha256_bytes(json.dumps(o).encode()) and frozen["registered_at_utc"] == REG
    o2 = copy.deepcopy(o); o2["a1_secondary"]["strata"] = ["posture"]                  # a changed subgroup set is a different plan
    res = results4(o)
    res["observation_plan"]["sha256"] = sha256_bytes(json.dumps(o).encode())
    rep2 = evaluate_v2(PLAN4, o2, json.dumps(o2).encode(), res)
    assert rep2["integrity_errors"] and not any(x["demonstrated"] for x in rep2["gates"])


def test_a1_flags_review_systematic_and_severe_never_change_the_verdict():
    wb = "DEV01-arm_raised-A"
    o = obs4(attempts=200, walking_block=wb)
    _, g = run(o, results4(o, misses={wb: 5}, outcomes={wb: [True] * 100 + [False] * 3 + [True] * 95 + [False] * 2}))
    a1 = g["A1-activation"]
    assert a1["primary"]["pooled"]["k"] == 1795 and a1["demonstrated"]                # 5 misses need 1,164 attempts; 1,800 run
    f = a1["secondary"]["flags"]
    assert f["REVIEW"] == {"background": ["walking"]} and f["SEVERE"] == {}
    assert "walking" in f["SYSTEMATIC"]["background"] and f["SYSTEMATIC"]["consecutive_misses_in_block"] == [f"DEV01/{wb}"]
    assert a1["review_required"] and not a1["severe_engineering_concern"]
    _, g = run(o, results4(o, misses={wb: 12}))
    a1 = g["A1-activation"]
    assert a1["secondary"]["flags"]["SEVERE"]["background"] == ["walking"] and a1["severe_engineering_concern"]
    assert not a1["demonstrated"] and any("pooled lower bound" in r for r in a1["not_demonstrated_reasons"])  # 12 misses need 2,092


def test_a1_per_posture_claim_is_separate():
    o = obs4(per_posture=True)
    _, g = run(o, results4(o))
    a1 = g["A1-activation"]
    assert a1["demonstrated"]                                                         # pooled 378 zero-miss attempts
    ppc = a1["per_posture_claim"]
    assert not ppc["demonstrated"] and sorted(ppc["failing_postures"]) == sorted(POSTURES) and ppc["zero_miss_attempts_per_posture"] == 368


def test_a1_blocks_outside_the_claim_are_excluded_and_unbalance_the_mix():
    o = obs4()
    o["activation_blocks"].append({"block_id": "DEV01-walking-A", "participant": "DEV01", "gesture": "hand_open", "posture": "walking",
                                   "strategy": "A", "session": "S1", "background": "rest", "movement": "static", "planned_attempts": 42})
    _, g = run(o, results4(o))
    a1 = g["A1-activation"]
    assert not a1["demonstrated"] and any(e["reason"].startswith("posture or gesture outside") for e in a1["excluded_blocks"])
    assert not a1["primary"]["posture_mix"]["balanced"]


def test_p2_participant_specific_threshold_matches_the_planning_table():
    o = obs4()
    _, g = run(o, results4(o, p2_misses={"DEV01": (7, 7), "DEV02": (0, 0), "DEV03": (1, 0)}))
    p2 = g["P2-after-redonning"]
    assert p2["claim"] == "participant_specific" and p2["status"] == "DEMONSTRATED"     # 232 trials, 14 failures still pass
    assert [r["max_failures"] for r in p2["planning"]] == [0, 14, 31]
    _, g = run(o, results4(o, p2_misses={"DEV01": (8, 8)}))
    p2 = g["P2-after-redonning"]
    assert p2["status"] == "NOT_DEMONSTRATED" and p2["participant_status"]["DEV01"] != "DEMONSTRATED"
    assert p2["mode_after_calibration"]["DEV01"] == "shadow" and p2["mode_after_calibration"]["DEV02"] == "shadow"


def test_p2_diagnostic_budget_independence_and_registered_count():
    o = obs4(p2={"claim": "participant_specific", "trials_per_participant": 36, "diagnostic_budget": True, "cluster": "participant"})
    _, g = run(o, results4(o))
    p2 = g["P2-after-redonning"]
    assert p2["status"] == "DIAGNOSTIC_ONLY" and not p2["demonstrated"]
    o = obs4()
    res = results4(o)
    del res["participants"]["DEV02"]["recognition"]["after_recalibration"]["calibration_trials_disjoint"]
    _, g = run(o, res)
    assert not g["P2-after-redonning"]["demonstrated"] and any("independence" in r for r in g["P2-after-redonning"]["not_demonstrated_reasons"])
    o = obs4(p2={"claim": "participant_specific", "trials_per_participant": 300, "diagnostic_budget": False, "cluster": "participant"})
    _, g = run(o, results4(o))
    assert not g["P2-after-redonning"]["demonstrated"] and g["P2-after-redonning"]["min_trials_per_participant"] == 300
    o = obs4(p2={"claim": None})
    _, g = run(o, results4(o))
    assert any("claim type not pre-registered" in r for r in g["P2-after-redonning"]["not_demonstrated_reasons"])


def test_p2_population_pooled_uses_the_design_effect_and_needs_clusters():
    assert _design_effect([(50, 50), (50, 50), (50, 50)])["deff"] == 1.0
    de = _design_effect([(100, 100), (80, 100), (100, 100), (80, 100)])
    assert de["icc"] > 0 and de["deff"] > 1 and de["n_eff"] < 400
    o = obs4(p2={"claim": "population_pooled", "trials_per_participant": 231, "diagnostic_budget": False, "cluster": "participant_session"})
    _, g = run(o, results4(o, p2_misses={"DEV01": (0, 20), "DEV02": (0, 0), "DEV03": (0, 0)}))
    p2 = g["P2-after-redonning"]
    assert p2["design_effect"]["clusters"] == 6 and p2["design_effect"]["deff"] > 1
    assert p2["pooled_design_adjusted"]["n_eff"] < p2["pooled_design_adjusted"]["n"]
    adj, raw = p2["pooled_design_adjusted"]["ci"][0], p2["pooled_unadjusted"]["ci"][0]
    assert adj < raw                                                                  # clustering widens the interval
    o = obs4(p2={"claim": "population_pooled", "trials_per_participant": 231, "diagnostic_budget": False, "cluster": "participant"})
    _, g = run(o, results4(o))
    assert not g["P2-after-redonning"]["demonstrated"] and any(">= 5 clusters" in r for r in g["P2-after-redonning"]["not_demonstrated_reasons"])


def test_a6_strict_census_six_events_and_separability_gate():
    o = obs4()
    late = {"DEV01": {"measured_at": "receiver", "events_s": [0.04] * 19 + [0.101], "detector_separable": True}}
    _, g = run(o, results4(o, a6=late))
    assert not g["A6-safe-stop"]["demonstrated"] and g["A6-safe-stop"]["deadline_exceedances"] == 1
    assert g["A6-safe-stop"]["distribution"]["p95"] <= 0.1                            # a fine p95 does not rescue the census
    assert not any(v["met_by_upper_bound"] for v in g["PS1-premature-stops"]["levels"].values())   # false stops never traded for latency
    nosep = {"DEV02": {"measured_at": "receiver", "events_s": [0.04] * 20}}
    _, g = run(o, results4(o, a6=nosep))
    assert not g["A6-safe-stop"]["demonstrated"] and any("separable" in r for r in g["A6-safe-stop"]["not_demonstrated_reasons"])
    res = results4(o)
    res["participants"]["DEV01"]["release_events"] = [
        {"t1_physical_release": 0.0, "t2_signal_change": 0.02, "t3_detected_release": 0.09, "t4_stop_issued": 0.092,
         "t5_stop_transmitted": 0.1, "t6_stop_confirmed_receiver": 0.13},
        {"t1_physical_release": None, "t2_signal_change": None, "t3_detected_release": 0.0, "t4_stop_issued": 0.001,
         "t5_stop_transmitted": 0.02, "t6_stop_confirmed_receiver": 0.15}]
    _, g = run(o, res)
    ev = g["A6-safe-stop"]["release_events"]
    assert ev["recorded"] == 2 and ev["missing_per_event"]["t1_physical_release"] == 1
    assert ev["intervals_s"]["t3_detected_release->t6_stop_confirmed_receiver"]["n"] == 2 and ev["a6_interval_exceedances"] == 1
    assert ev["intervals_s"]["t1_physical_release->t3_detected_release"]["n"] == 1


def test_u1_one_sided_bound_episode_count_categories_and_intended_success():
    o = obs4()
    one = {"DEV01": [{"category": "unk_wave", "episodes": 100, "potential_commands": 1}],
           "DEV02": [{"category": "unk_wave", "episodes": 100, "potential_commands": 0}],
           "DEV03": [{"category": "unk_point", "episodes": 100, "potential_commands": 0}]}
    _, g = run(o, results4(o, unknown=one))
    u1 = g["U1-unknown-screening"]
    assert u1["upper_one_sided_95"] == pytest.approx(0.015715, abs=1e-5) and not u1["demonstrated"]
    few = {p: [{"category": "unk_wave", "episodes": 80, "potential_commands": 0}] for p in PARTS}
    _, g = run(o, results4(o, unknown=few))
    assert not g["U1-unknown-screening"]["demonstrated"] and any("episode count" in r for r in g["U1-unknown-screening"]["not_demonstrated_reasons"])
    seen = {p: [{"category": "unk_wave", "episodes": 100, "potential_commands": 0},
                {"category": "hand_close_from_training", "episodes": 50, "potential_commands": 4}] for p in PARTS}
    _, g = run(o, results4(o, unknown=seen))
    u1 = g["U1-unknown-screening"]
    assert u1["episodes"] == 300 and len(u1["outside_registered_categories"]) == 3 and u1["demonstrated"]
    assert u1["zero_event_episodes_needed"] == 299
    wb = "DEV01-arm_raised-A"                                                      # intended success collapses -> not credited
    _, g = run(o, results4(o, misses={wb: 30, "DEV02-seated_desk-A": 30}))
    assert g["A1-activation"]["primary"]["pooled"]["value"] < 0.95
    assert not g["U1-unknown-screening"]["demonstrated"]
    assert any("intended activation success" in r for r in g["U1-unknown-screening"]["not_demonstrated_reasons"])


def test_ps1_levels_by_upper_bound_with_per_session_rows():
    o = obs4()
    hi = {p: [{"session": "S1", "engaged_minutes": 5.0, "premature_stops": 12, "intended_actions": 20, "completed_actions": 14}] for p in PARTS}
    _, g = run(o, results4(o, holds=hi))
    ps = g["PS1-premature-stops"]
    assert not ps["demonstrated"] and ps["pooled"]["rate"] == pytest.approx(2.4)
    assert ps["strictest_level_met"] is None and ps["pooled"]["ci"][1] > 3.0           # 36 stops in 15 min: upper bound > 3/min
    assert len(ps["per_participant_session"]) == 3 and ps["intended_action_completion"]["value"] == pytest.approx(42 / 60)
    lo = {p: [{"session": "S1", "engaged_minutes": 30.0, "premature_stops": 0, "intended_actions": 10, "completed_actions": 10},
              {"session": "S2", "engaged_minutes": 30.0, "premature_stops": 1, "intended_actions": 10, "completed_actions": 10}] for p in PARTS}
    _, g = run(o, results4(o, holds=lo))
    ps = g["PS1-premature-stops"]
    assert ps["demonstrated"] and ps["strictest_level_met"] == "long_term" and len(ps["per_participant_session"]) == 6


def test_revision_3_plan_reports_are_unchanged():
    from test_m11b_stats_r3 import obs3, results3
    o = obs3()
    res = results3(o)
    b = json.dumps(o).encode()
    res["observation_plan"]["sha256"] = sha256_bytes(b)
    rep = evaluate_v2(PLAN3, o, b, res)
    assert rep["schema"] == REPORT_SCHEMA_R3 and "external_actions_permitted" not in rep
    ids = [x["id"] for x in rep["gates"]]
    assert "U1-unknown-screening" not in ids and "PS1-premature-stops" not in ids
    a1 = next(x for x in rep["gates"] if x["id"] == "A1-activation")
    assert "primary" in a1 and "posture_mix" not in a1["primary"]
