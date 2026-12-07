"""M13 statistical plan revision 5 (directive M13 §3-§5): U1 with >= 3 registered held-out families, cluster-aware bound,
per-category reporting without pass claims, unarmed background exposure, frequency sensitivity, intended-command success
co-primary; P2 population-pooled primary with participant-aware interval and full per-participant / per-session report;
A1 equal-thirds controlled-test mixture. Synthetic logs only (R0: software correctness)."""
import copy
import json
from pathlib import Path

from gesture_os.sensing.gates_v2 import REPORT_SCHEMA_R4, REPORT_SCHEMA_R5_1, evaluate_v2, sha256_bytes

ROOT = Path(__file__).resolve().parents[2]
PLAN5 = json.loads((ROOT / "research/m13/e1_statistical_plan.json").read_text())
PLAN4 = json.loads((ROOT / "research/m12/e1_statistical_plan.json").read_text())
REG = "2027-01-10T09:00:00Z"
POSTURES = ["seated_desk", "standing_neutral", "arm_raised"]
PARTS = [f"DEV0{i}" for i in range(1, 6)]
CATS = [{"category": "unk_wave", "family": "deliberate_unknown_and_near_miss", "planned_episodes": 100,
         "excluded_from_training_tuning_selection": True},
        {"category": "pour_water", "family": "everyday_activities", "planned_episodes": 100, "excluded_from_training_tuning_selection": True},
        {"category": "invalid_twist", "family": "invalid_while_armed", "planned_episodes": 100, "excluded_from_training_tuning_selection": True}]


def obs5(unknown=None, p2_claim="population_pooled", postures=None, weights=None, arm_s=60.0, background=True):
    po = postures or POSTURES
    blocks = [{"block_id": f"{p}-{x}", "participant": p, "gesture": "hand_open", "posture": x, "strategy": "A", "session": "S1",
               "background": "rest", "movement": "static", "planned_attempts": 30} for p in PARTS for x in po]
    return {"schema": "gesture-os/e1-observation-plan@1", "plan_id": "R5", "registered_at_utc": REG, "registered_by": "test fixture",
            "interaction_config_id": "cfg-5", "activation_blocks": blocks, "monitoring_periods": [],
            "a1_primary": {"claim": "pooled", "acceptance_strategy": "A", "postures": list(po),
                           "posture_weights": weights or {x: 1 / 3 for x in po}, "gestures": ["hand_open"], "inclusion": "DEV01-05",
                           "success_definition": "detection inside the registered window", "per_posture_claim": False,
                           **({"arm_raised_max_interval_s": arm_s} if arm_s is not None else {})},
            "a1_secondary": {"strata": ["posture", "participant"]}, "a2_background_categories": [],
            "p2_primary": {"claim": p2_claim, "trials_per_participant": 231, "diagnostic_budget": False, "cluster": "participant_session"},
            "unknown_screening": unknown if unknown is not None else {"categories": copy.deepcopy(CATS), "planned_episodes": 300, "icc_floor": 0.05},
            "background_exposure_periods": ([{"period_id": f"BG-{p}", "participant": p, "activity": "desk work", "planned_hours": 6.0,
                                              "armed": False} for p in PARTS] if background else [])}


def results5(o, unknown_k=None, bg_events=0, p2_miss=None, intended=(200, 196), used=None, meas=None, episodes_each=20):
    P = {}
    for b in o["activation_blocks"]:
        P.setdefault(b["participant"], {"activation_blocks": [], "monitoring_periods": []})["activation_blocks"].append(
            {**{k: b[k] for k in ("block_id", "gesture", "posture", "strategy")}, "started_utc": "2027-01-11T10:00:00Z",
             "attempts": 30, "detected": 30, "completed": True, "stop_reason": "planned_end"})
    for i, (pid, d) in enumerate(P.items()):
        m1, m2 = (p2_miss or {}).get(pid, (5, 6))
        d["recognition"] = {"within_session": {"trials": 64, "correct": 64},
                            "after_recalibration": {"trials": 240, "correct": 240 - m1 - m2, "calibration_trials_disjoint": True,
                                                    "sessions": [{"session": "S2", "donning": 2, "trials": 120, "correct": 120 - m1,
                                                                  "recalibration_s": 45.0 + i, "calibration_trials": 40},
                                                                 {"session": "S3", "donning": 3, "trials": 120, "correct": 120 - m2,
                                                                  "recalibration_s": 50.0 + i, "calibration_trials": 40}]}}
        d["recalibration"] = {"duration_s": [45.0 + i, 50.0 + i], "session_type": ["E1a", "E1a"]}
        d["safe_stop"] = {"measured_at": "receiver", "events_s": [0.04] * 5, "detector_separable": True}
        d["latency"] = {"action_s": [0.05] * 10, "feedback_s": [0.08] * 10}
        d["unknown_episodes"] = [{"category": c["category"], "session": s, "episodes": episodes_each, "armed": True,
                                  "episodes_with_command": (unknown_k or {}).get((pid, c["category"], s), 0),
                                  "potential_commands": (unknown_k or {}).get((pid, c["category"], s), 0)}
                                 for c in CATS for s in ("S2", "S3")]
        d["background_exposure"] = [{"period_id": f"BG-{pid}", "hours": 6.0, "armed": False, "unintended_activations": 0,
                                     "potential_commands": bg_events if i == 0 else 0}]
        d["intended_commands"] = {"attempted": intended[0] // len(PARTS), "completed": intended[1] // len(PARTS)}
        d["hold_control"] = []
    r = {"schema": "gesture-os/e1-results@2", "vocabulary": ["hand_open"], "interaction_config_id": "cfg-5",
         "observation_plan": {"plan_id": o["plan_id"], "sha256": ""}, "dispatcher": {"mode": "dry_run"}, "participants": P}
    if used:
        r["unknown_categories_used_in_development"] = used
    if meas is not None:
        r["measured_armed_unknown_episodes_per_hour"] = meas
    return r


def run(o, res, plan=PLAN5):
    b = json.dumps(o).encode()
    res["observation_plan"]["sha256"] = sha256_bytes(b)
    rep = evaluate_v2(plan, o, b, res)
    return rep, {g["id"]: g for g in rep["gates"]}


def test_plan_revision_5_contents_and_revision_4_kept():
    assert PLAN5["revision"] == 5 and PLAN4["revision"] == 4
    u = PLAN5["gates"]["U1-unknown-screening"]
    assert u["target"] == 0.01 and u["governing_requirement_per_hour"] == 0.125
    assert u["revision5"]["min_categories"] == 3 and u["revision5"]["min_episodes"] == 299
    assert u["revision5"]["sensitivity_episodes_per_hour"] == [1, 10, 100]
    assert PLAN5["gates"]["P2-after-redonning"]["target"] == 0.9 and PLAN5["gates"]["P3-recalibration-time"]["target"] == 60.0
    assert PLAN5["gates"]["A1-activation"]["target"] == 0.99
    assert "does not demonstrate a 99 % rate during natural daily use" in PLAN5["gates"]["A1-activation"]["controlled_mixture_r5"]["statement"]
    assert "revision5" not in PLAN4["gates"]["U1-unknown-screening"]                      # revision 4 untouched


def test_icc_floor_raises_the_episodes_needed():
    # 600 zero-event episodes in 10 clusters of 60: with ICC floor 0.05 the design effect is 3.95 -> n_eff 152 < 299
    rep, g = run(obs5(), results5(obs5()))
    assert rep["schema"] == REPORT_SCHEMA_R5_1          # M14a: @7 = @6 values + APPROXIMATE labels on clustered intervals
    u = g["U1-unknown-screening"]
    assert u["episodes"] == 600 and u["episodes_with_command"] == 0 and u["upper_one_sided_95_naive"] < 0.01
    assert abs(u["cluster_adjustment"]["deff"] - 3.95) < 1e-9 and u["upper_one_sided_95_cluster_aware"] > 0.01
    assert not u["demonstrated"] and u["zero_event_episodes_needed_with_deff"] == 1182


def test_clean_revision_5_run_passes_screening_but_never_permits_external_actions():
    u5 = {"categories": copy.deepcopy(CATS), "planned_episodes": 300, "icc_floor": 0.01}
    rep, g = run(obs5(unknown=u5), results5(obs5(unknown=u5)))
    u = g["U1-unknown-screening"]
    assert u["upper_one_sided_95_cluster_aware"] > u["upper_one_sided_95_naive"]          # ICC floor widens the bound
    assert u["demonstrated"], u["not_demonstrated_reasons"]
    assert u["sufficient_for_external_actions"] is False and rep["external_actions_permitted"] is False
    assert all(v["category_claim"].startswith("NO CATEGORY-SPECIFIC CLAIM") for v in u["per_category"].values())
    assert [s["episodes_per_hour"] for s in u["sensitivity"]] == [1.0, 10.0, 100.0]


def test_u1_requires_three_families_exclusion_and_no_development_use():
    u5 = {"categories": copy.deepcopy(CATS[:2]), "planned_episodes": 300, "icc_floor": 0.05}
    _, g = run(obs5(unknown=u5), results5(obs5(unknown=u5)))
    assert any(">= 3 held-out categories" in r for r in g["U1-unknown-screening"]["not_demonstrated_reasons"])
    cats = copy.deepcopy(CATS); cats[0]["excluded_from_training_tuning_selection"] = False
    u5 = {"categories": cats, "planned_episodes": 300, "icc_floor": 0.05}
    _, g = run(obs5(unknown=u5), results5(obs5(unknown=u5)))
    assert any("exclusion from training" in r for r in g["U1-unknown-screening"]["not_demonstrated_reasons"])
    _, g = run(obs5(), results5(obs5(), used=["pour_water"]))
    assert any("used in training, tuning or selection" in r for r in g["U1-unknown-screening"]["not_demonstrated_reasons"])
    u5 = {"categories": copy.deepcopy(CATS), "planned_episodes": 300}
    _, g = run(obs5(unknown=u5), results5(obs5(unknown=u5)))
    assert any("ICC floor" in r for r in g["U1-unknown-screening"]["not_demonstrated_reasons"])


def test_u1_cluster_dependence_widens_the_bound():
    # 3 events concentrated in one participant-session vs spread out: the observed ICC raises the design effect
    conc = {("DEV01", "unk_wave", "S2"): 3}
    spread = {("DEV01", "unk_wave", "S2"): 1, ("DEV03", "pour_water", "S3"): 1, ("DEV05", "invalid_twist", "S2"): 1}
    u0 = {"categories": copy.deepcopy(CATS), "planned_episodes": 300, "icc_floor": 0.0}
    _, gc = run(obs5(unknown=u0), results5(obs5(unknown=u0), unknown_k=conc))
    _, gs = run(obs5(unknown=u0), results5(obs5(unknown=u0), unknown_k=spread))
    c, s = gc["U1-unknown-screening"], gs["U1-unknown-screening"]
    assert c["cluster_adjustment"]["deff"] > s["cluster_adjustment"]["deff"] >= 1.0
    assert c["upper_one_sided_95_cluster_aware"] > s["upper_one_sided_95_cluster_aware"]


def test_u1_background_exposure_and_sensitivity_with_measured_frequency():
    _, g = run(obs5(background=False), results5(obs5(background=False)))
    assert any("background-exposure periods must be registered" in r for r in g["U1-unknown-screening"]["not_demonstrated_reasons"])
    _, g = run(obs5(), results5(obs5(), bg_events=1, meas=4.0))
    u = g["U1-unknown-screening"]
    bg = u["background_exposure"]
    assert bg["hours"] == 30.0 and bg["potential_commands"] == 1
    assert abs(bg["zero_event_hours_needed_for_governing"] - 23.97) < 0.01
    assert u["sensitivity"][-1]["frequency"] == "measured" and u["sensitivity"][-1]["episodes_per_hour"] == 4.0
    # at 100 episodes/h even a passing screening bound is far above 0.125/h
    assert u["sensitivity"][2]["within_governing_limit"] is False


def test_u1_intended_command_success_is_co_primary():
    _, g = run(obs5(), results5(obs5(), intended=(200, 180)))
    u = g["U1-unknown-screening"]
    assert u["co_primary_intended_command_success"]["value"] == 0.9
    assert not u["demonstrated"] and any("intended-command success" in r for r in u["not_demonstrated_reasons"])


def test_p2_population_pooled_primary_with_full_report():
    _, g = run(obs5(p2_claim="participant_specific"), results5(obs5(p2_claim="participant_specific")))
    assert any("population_pooled" in r for r in g["P2-after-redonning"]["not_demonstrated_reasons"])
    miss = {"DEV01": (5, 6), "DEV02": (4, 5), "DEV03": (25, 20), "DEV04": (3, 4), "DEV05": (6, 5)}
    _, g = run(obs5(), results5(obs5(), p2_miss=miss))
    r5 = g["P2-after-redonning"]["revision5"]
    assert r5["below_target"]["point_below_90"] == ["DEV03"]
    assert "DEV03/S2" in r5["below_target"]["sessions_point_below_90"]
    assert r5["worst_cases"]["participant"] == "DEV03" and r5["worst_cases"]["sessions"][0]["participant"] == "DEV03"
    assert r5["sample_sizes"]["sessions"] == 10 and r5["sample_sizes"]["evaluation_trials"] == 1200
    assert r5["recalibration"]["over_target"] == 0 and r5["targets_unchanged"] == {"accuracy": 0.9, "quick_recalibration_s": 60.0}
    assert r5["statement"] == "Population-pooled feasibility does not mean every user meets the 90% target."
    aw = r5["participant_aware_pooled"]
    assert aw["deff_used"] >= max(d for d in (r5["design_effect_participant"]["deff"], r5["design_effect_participant_session"]["deff"]))
    assert aw["n_eff"] < aw["n"]


def test_a1_requires_equal_thirds_and_arm_raised_interval():
    o = obs5(postures=["seated_desk", "standing", "arm_raised"])
    _, g = run(o, results5(o))
    assert any("equal thirds" in r for r in g["A1-activation"]["not_demonstrated_reasons"])
    o = obs5(arm_s=None)
    _, g = run(o, results5(o))
    assert any("arm-raised interval" in r for r in g["A1-activation"]["not_demonstrated_reasons"])
    o = obs5()
    _, g = run(o, results5(o))
    a1 = g["A1-activation"]
    assert set(a1["per_posture"]["results"]) == set(POSTURES)
    assert "natural daily use" in a1["controlled_mixture_statement"]
    assert not any("equal thirds" in r or "arm-raised" in r for r in a1["not_demonstrated_reasons"])


def test_revision_4_plan_still_produces_revision_4_report():
    o = obs5()
    o["unknown_screening"] = {"heldout_categories": ["unk_wave"], "planned_episodes": 299, "episodes_per_hour_assumed": 100}
    rep, g = run(o, results5(o), plan=PLAN4)
    assert rep["schema"] == REPORT_SCHEMA_R4
    assert "revision5" not in g["P2-after-redonning"] and "cluster_adjustment" not in g["U1-unknown-screening"]
