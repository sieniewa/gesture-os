"""M10 E1 evaluator v2: zero-failure sample sizes, stratification, registered/complete observation plans, shadow vs actual
external actions, dispatcher integrity, p95 outliers and receiver-side safe-stop census. Synthetic logs only."""
import copy
import json
from pathlib import Path

import pytest

from gesture_os.sensing.gates import clopper_pearson, poisson_rate_ci
from gesture_os.sensing.gates_v2 import evaluate_v2, sha256_bytes, trials_needed_given_failures

ROOT = Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT / "research/m10/e1_statistical_plan.json").read_text())
REG = "2027-01-10T09:00:00Z"


def observation(attempts=100, hours=15.0):
    return {"schema": "gesture-os/e1-observation-plan@1", "plan_id": "TEST-PLAN", "registered_at_utc": REG, "registered_by": "test fixture",
            "interaction_config_id": "cfg-1",
            "activation_blocks": [{"block_id": f"{p}-{g}-{c}", "participant": p, "gesture": g, "condition": c, "planned_attempts": attempts}
                                  for p in ("DEV01", "DEV02") for g in ("hand_open", "double_tap") for c in ("seated", "walking")],
            "monitoring_periods": [{"period_id": f"{p}-MP1", "participant": p, "condition": "desk_work", "planned_hours": hours} for p in ("DEV01", "DEV02")]}


def results(obs, mode="enabled", misses=None, events=0, shadow=0):
    b = json.dumps(obs).encode()
    misses = misses or {}
    P = {}
    for blk in obs["activation_blocks"]:
        P.setdefault(blk["participant"], {"activation_blocks": [], "monitoring_periods": []})["activation_blocks"].append(
            {"block_id": blk["block_id"], "gesture": blk["gesture"], "condition": blk["condition"], "started_utc": "2027-01-11T10:00:00Z",
             "attempts": blk["planned_attempts"], "detected": blk["planned_attempts"] - misses.get(blk["block_id"], 0), "completed": True,
             "stop_reason": "planned_end"})
    for i, mp in enumerate(obs["monitoring_periods"]):
        P[mp["participant"]]["monitoring_periods"].append(
            {"period_id": mp["period_id"], "condition": mp["condition"], "started_utc": "2027-01-12T08:00:00Z", "monitored_hours": mp["planned_hours"],
             "completed": True, "stop_reason": "planned_end", "shadow_actions": 40 + shadow, "shadow_unintended": shadow if i == 0 else 0,
             "executed_actions": (40 + events) if mode == "enabled" else 0, "executed_unintended": events if i == 0 else 0})
    for pid, d in P.items():
        d["latency"] = {"action_s": [0.05] * 60, "feedback_s": [0.08] * 199 + [0.35]}
        d["safe_stop"] = {"measured_at": "receiver", "events_s": [0.04] * 20}
        d["recognition"] = {"within_session": {"trials": 64, "correct": 64}, "after_recalibration": {"trials": 64, "correct": 60}}
        d["recalibration"] = {"duration_s": [48.0, 55.0]}
    return b, {"schema": "gesture-os/e1-results@2", "vocabulary": ["a", "b", "c", "d", "e", "f"], "interaction_config_id": "cfg-1",
               "observation_plan": {"plan_id": obs["plan_id"], "sha256": sha256_bytes(b)},
               "dispatcher": {"mode": mode, "e1b_gate_ref": {"file": "e1b.pdf", "sha256": "ab" * 32} if mode == "enabled" else None},
               "participants": P}


def run(obs, b, res):
    rep = evaluate_v2(PLAN, obs, b, res)
    return rep, {g["id"]: g for g in rep["gates"]}


def test_sample_size_rules():
    assert trials_needed_given_failures(0.99, 0) == 368                       # directive: 368 zero-miss trials
    for f in (1, 3):
        n = trials_needed_given_failures(0.99, f)
        assert clopper_pearson(n - f, n)[0] >= 0.99 > clopper_pearson(n - 1 - f, n - 1)[0]
    assert abs(poisson_rate_ci(0, 29.5)[1] - 0.125) < 0.001                   # directive: ~29.5 event-free hours


def test_a1_stratified_and_registered():
    obs = observation(attempts=100)                                           # 8 blocks x 100 = 800 attempts
    b, res = results(obs)
    rep, g = run(obs, b, res)
    a1 = g["A1-activation"]
    assert not rep["integrity_errors"] and a1["demonstrated"] and a1["pooled"]["n"] == 800
    assert set(a1["strata"]) >= {"participant", "gesture", "condition", "gesture x condition"} and len(a1["strata"]["gesture x condition"]) == 4
    assert a1["assumptions"] and "independent" in " ".join(a1["assumptions"])
    # three misses concentrated in one stratum (197/200 < 0.99): the pooled bound may still pass, but the stratum point estimate fails
    b, res = results(obs, misses={"DEV01-double_tap-walking": 3})
    _, g = run(obs, b, res)
    a1 = g["A1-activation"]
    assert not a1["demonstrated"] and a1["misses"] == 3 and "double_tap | walking" in a1["strata_below_target"]["gesture x condition"]
    assert a1["trials_needed_given_failures"] == trials_needed_given_failures(0.99, 3)
    # opportunistic early stop of one block -> not demonstrated even with zero misses
    b, res = results(obs)
    blk = res["participants"]["DEV02"]["activation_blocks"][0]
    blk.update(attempts=60, detected=60, completed=False, stop_reason="stopped early: looked good")
    _, g = run(obs, b, res)
    assert not g["A1-activation"]["demonstrated"] and g["A1-activation"]["incomplete_blocks"]
    # a block run before the plan was registered is excluded (and listed)
    b, res = results(obs)
    res["participants"]["DEV01"]["activation_blocks"][0]["started_utc"] = "2027-01-09T10:00:00Z"
    _, g = run(obs, b, res)
    assert g["A1-activation"]["excluded_blocks"] and g["A1-activation"]["missing_blocks"] and not g["A1-activation"]["demonstrated"]


def test_a2_actual_vs_shadow_and_integrity():
    obs = observation(hours=15.0)                                             # 30 h registered
    b, res = results(obs, mode="enabled", events=0, shadow=3)
    rep, g = run(obs, b, res)
    a2 = g["A2-accidental-actions"]
    assert a2["demonstrated"] and a2["actual_external"]["events"] == 0 and a2["shadow_estimate"]["events"] == 3
    assert "NOT A2" in a2["shadow_estimate"]["label"]
    # 29 h is not enough
    obs29 = observation(hours=14.5); b, res = results(obs29)
    _, g = run(obs29, b, res)
    assert not g["A2-accidental-actions"]["demonstrated"]
    # shadow mode: never an A2 demonstration, even with zero shadow events
    b, res = results(obs, mode="disabled")
    rep, g = run(obs, b, res)
    assert not rep["integrity_errors"] and not g["A2-accidental-actions"]["demonstrated"]
    assert g["A2-accidental-actions"]["shadow_estimate"]["upper_bound_pass"]
    assert not g["A4-action-latency"]["demonstrated"] and g["A5-feedback-latency"]["n"] == 400
    # executed external action while disabled -> integrity error, nothing demonstrated
    b, res = results(obs, mode="disabled")
    res["participants"]["DEV01"]["monitoring_periods"][0].update(executed_actions=1)
    rep, g = run(obs, b, res)
    assert rep["integrity_errors"] and not any(x["demonstrated"] for x in rep["gates"])
    # enabled without E1b reference, wrong plan hash, changed configuration -> integrity errors
    b, res = results(obs); res["dispatcher"]["e1b_gate_ref"] = None
    assert run(obs, b, res)[0]["integrity_errors"]
    b, res = results(obs)
    assert run(obs, b + b" ", res)[0]["integrity_errors"]
    b, res = results(obs); res["interaction_config_id"] = "cfg-2"
    assert run(obs, b, res)[0]["integrity_errors"]
    # an event in an early-stopped period still counts; that period's hours do not
    b, res = results(obs, events=1)
    res["participants"]["DEV01"]["monitoring_periods"][0].update(completed=False, monitored_hours=3.0, stop_reason="early stop")
    _, g = run(obs, b, res)
    a2 = g["A2-accidental-actions"]
    assert a2["actual_external"]["events"] == 1 and a2["actual_external"]["hours"] == 15.0 and a2["incomplete_periods"] and not a2["demonstrated"]


def test_latency_outliers_and_safe_stop_census():
    obs = observation()
    b, res = results(obs)
    _, g = run(obs, b, res)
    a5 = g["A5-feedback-latency"]
    assert len(a5["outliers_above_target"]) == 2 and a5["outliers_above_target"][0]["value_s"] == 0.35   # listed, p95 may pass
    assert a5["demonstrated"] and g["A6-safe-stop"]["demonstrated"] and g["A6-safe-stop"]["n"] == 40
    res2 = copy.deepcopy(res)
    res2["participants"]["DEV02"]["safe_stop"]["events_s"][3] = None
    res2["participants"]["DEV01"]["safe_stop"]["events_s"][7] = 0.13
    _, g = run(obs, b, res2)
    f = g["A6-safe-stop"]["failures"]
    assert not g["A6-safe-stop"]["demonstrated"] and {x["failure"] for x in f} == {"missing stop event", "late"}
    res3 = copy.deepcopy(res); res3["participants"]["DEV01"]["safe_stop"]["measured_at"] = "host"
    assert not run(obs, b, res3)[1]["A6-safe-stop"]["demonstrated"]
    # P2 per participant: 60/64 has a lower bound below 0.9 -> not demonstrated, point estimate reported
    assert not g["P2-after-redonning"]["demonstrated"] and g["P2-after-redonning"]["point_pass"]


def test_schema_guard():
    obs = observation(); b, res = results(obs); res["schema"] = "gesture-os/e1-results@1"
    with pytest.raises(ValueError):
        evaluate_v2(PLAN, obs, b, res)
