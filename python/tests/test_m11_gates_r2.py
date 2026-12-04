"""M11 statistical plan revision 2 (two-sided 95 % APPROVED): pre-registered A1 consistency, A2 primary denominator with
incomplete periods reported separately + partial-exposure sensitivity, A4 components / shadow mode, A5 distribution, A6
missing confirmations and deadline exceedances. Synthetic logs only."""
import json
from pathlib import Path

from gesture_os.sensing.gates_v2 import evaluate_v2, sha256_bytes

from test_m10_gates_v2 import observation, results

ROOT = Path(__file__).resolve().parents[2]
PLAN2 = json.loads((ROOT / "research/m11/e1_statistical_plan.json").read_text())


def obs2(**kw):
    o = observation(**kw)
    o["a1_consistency"] = {"strata": ["participant", "gesture x condition"], "min_point_estimate": 0.99, "min_lower_bound": None}
    return o


def run(obs, b, res):
    b = json.dumps(obs).encode()
    res["observation_plan"]["sha256"] = sha256_bytes(b)
    rep = evaluate_v2(PLAN2, obs, b, res)
    return rep, {g["id"]: g for g in rep["gates"]}


def test_plan_revision_and_approval():
    assert PLAN2["revision"] == 2 and PLAN2["confidence"] == 0.95 and "APPROVED" in PLAN2["status"]


def test_a1_requires_preregistered_consistency_and_pooled_cannot_hide_a_stratum():
    o = observation(attempts=100)                      # no a1_consistency registered
    b, res = results(o)
    rep, g = run(o, b, res)
    assert rep["schema"] == "gesture-os/e1-gate-report@3"
    assert not g["A1-activation"]["demonstrated"]
    assert any("not pre-registered" in r for r in g["A1-activation"]["not_demonstrated_reasons"])
    o = obs2(attempts=400)
    b, res = results(o)
    _, g = run(o, b, res)
    assert g["A1-activation"]["demonstrated"]
    # 5 misses in one block: pooled 3195/3200 still passes, but the registered participant x gesture x condition stratum
    # (395/400 = 0.9875) fails, so the pooled result cannot hide it
    o["a1_consistency"]["strata"].append("participant x gesture x condition")
    b, res = results(o, misses={"DEV01-double_tap-walking": 5})
    _, g = run(o, b, res)
    a1 = g["A1-activation"]
    assert a1["pooled"]["demonstrated"] and not a1["demonstrated"]
    assert a1["consistency"]["failing_strata"]["participant x gesture x condition"] == ["DEV01 | double_tap | walking"]
    assert a1["consistency"]["failing_strata"]["participant"] == [] and a1["consistency"]["failing_strata"]["gesture x condition"] == []


def test_a2_incomplete_period_reported_separately_with_sensitivity():
    o = obs2(hours=15.0)
    b, res = results(o)
    o["monitoring_periods"].append({"period_id": "DEV01-MP2", "participant": "DEV01", "condition": "walking", "planned_hours": 20.0})
    res["participants"]["DEV01"]["monitoring_periods"].append(
        {"period_id": "DEV01-MP2", "condition": "walking", "started_utc": "2027-01-13T08:00:00Z", "monitored_hours": 5.0, "completed": False,
         "stop_reason": "participant unavailable", "shadow_actions": 3, "shadow_unintended": 1, "executed_actions": 3, "executed_unintended": 0})
    _, g = run(o, b, res)
    a2 = g["A2-accidental-actions"]
    assert a2["actual_external"]["hours"] == 30.0 and a2["incomplete_periods"]
    assert a2["sensitivity_partial_exposure"]["actual"]["hours"] == 35.0
    assert a2["shadow_estimate"]["events"] == 1                      # the event in the incomplete period still counts
    assert a2["demonstrated"]                                        # 0 actual events in 30 complete hours; incomplete no longer voids
    assert "NOT inferred" not in a2["inference_note"] and "neither is inferred" in a2["inference_note"]
    # a registered period that never started blocks
    o["monitoring_periods"].append({"period_id": "DEV02-MP2", "participant": "DEV02", "condition": "walking", "planned_hours": 5.0})
    _, g = run(o, b, res)
    assert not g["A2-accidental-actions"]["demonstrated"]


def test_a4_shadow_components_a5_distribution_a6_categories():
    o = obs2()
    b, res = results(o, mode="dry_run")
    for d in res["participants"].values():
        d["latency"]["action_components"] = {"inference_s": [0.004] * 60, "dispatch_scheduling_s": [0.001] * 60, "simulated_transport_s": [0.02] * 60}
        d["safe_stop"]["events_s"] = [0.04] * 18 + [None, 0.15]
    _, g = run(o, b, res)
    a4 = g["A4-action-latency"]
    assert not a4["demonstrated"] and any("NOT DEMONSTRABLE in shadow mode" in r for r in a4["not_demonstrated_reasons"])
    assert set(a4["components"]) == {"inference_s", "dispatch_scheduling_s", "simulated_transport_s"}
    a5 = g["A5-feedback-latency"]
    assert a5["distribution"]["above_target"] == 2 and sum(a5["distribution"]["histogram"]["counts"]) == 400
    a6 = g["A6-safe-stop"]
    assert a6["missing_confirmations"] == 2 and a6["deadline_exceedances"] == 2 and not a6["demonstrated"]
