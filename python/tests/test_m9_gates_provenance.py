"""M9: acceptance-gate statistics/evaluator, research/product data separation, GRABMyo audit helpers and outputs."""
import copy
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.sensing import gates as G  # noqa: E402
from gesture_os import data_provenance as DP  # noqa: E402
from gesture_os.sensing.emg_baseline import common_average, longitudinal_bipolar, causal_bandpass  # noqa: E402

GATES = json.loads((ROOT / "research/m9/acceptance_gates.json").read_text())


def test_interval_statistics():
    lo, hi = G.clopper_pearson(0, 10)
    assert lo == 0 and abs(hi - (1 - 0.025 ** (1 / 10))) < 1e-9
    assert G.trials_needed_for_proportion(0.99) == 368                 # two-sided 95 %
    assert abs(G.clopper_pearson(368, 368)[0] - 0.99) < 2e-4 and G.clopper_pearson(367, 367)[0] < 0.99
    lo, hi = G.poisson_rate_ci(0, 8.0)
    assert lo == 0 and abs(hi - 3.6889 / 8) < 1e-3                       # 8 h, 0 events: NOT <= 0.125/h
    assert abs(G.exposure_needed(0.125) - 29.51) < 0.01
    p, lo, hi = G.quantile_ci(np.arange(1, 101), 0.95)
    assert p == 96 and lo <= 95 <= hi
    assert math.isnan(G.quantile_ci([1, 2, 3], 0.95)[2])                 # too few samples for an upper bound


def results(n_attempts=400, misses=0, events=0, hours=40.0, lat=0.05, stop=0.03, within=(190, 200), after=(182, 200)):
    rng = np.random.default_rng(0)
    p = {"activation": {"attempts": n_attempts, "detected": n_attempts - misses},
         "false_actions": {"events": events, "monitored_hours": hours, "background_hours": hours * 0.7},
         "recognition": {"within_session": {"trials": within[1], "correct": within[0]}, "after_recalibration": {"trials": after[1], "correct": after[0]}},
         "recalibration": {"duration_s": [45.0, 50.0]},
         "latency": {"action_s": (lat + 0.01 * rng.random(300)).tolist(), "feedback_s": (lat + 0.02 * rng.random(300)).tolist(), "safe_stop_s": [stop] * 50}}
    return {"schema": "gesture-os/e1-results@1", "vocabulary": list("abcdefg"), "participants": {"P01": p, "P02": copy.deepcopy(p)}}


def gate(rep, gid):
    return next(g for g in rep["gates"] if g["id"].startswith(gid))


def test_gate_evaluator_pass_and_fail():
    rep = G.evaluate(GATES, results())
    assert gate(rep, "A1")["demonstrated"] and gate(rep, "A2")["demonstrated"] and gate(rep, "A4")["demonstrated"]
    assert gate(rep, "A6")["exceedances"] == 0 and gate(rep, "A3")["value"] == 7
    assert rep["all_approved_demonstrated"]
    short = G.evaluate(GATES, results(hours=4.0))                          # 8 h total, zero events: point pass, NOT demonstrated
    a2 = gate(short, "A2")
    assert a2["point_pass"] and not a2["demonstrated"] and a2["hours_needed_if_zero_events"] > 29
    bad = G.evaluate(GATES, results(stop=0.12, after=(160, 200)))
    assert not gate(bad, "A6")["point_pass"] and gate(bad, "A6")["exceedances"] == 100
    assert "W1-poor-generalisation" in bad["warnings"] and not bad["all_approved_demonstrated"]
    few = G.evaluate(GATES, results(n_attempts=100))                       # 100/100 detected: point pass, not demonstrated
    assert gate(few, "A1")["point_pass"] and not gate(few, "A1")["demonstrated"]


def test_per_participant_breakdown_catches_one_bad_participant():
    r = results()
    r["participants"]["P02"]["recognition"]["within_session"] = {"trials": 200, "correct": 170}
    p1 = gate(G.evaluate(GATES, r), "P1")
    assert p1["participants_below_target"] == ["P02"] and not p1["point_pass"]


def test_manifests_valid_and_violations_detected():
    reg, prod, res, ck = DP.load()
    assert DP.check_manifests(reg, prod, res, ck) == []
    p2 = copy.deepcopy(prod); p2["datasets"].append({"id": "emg2pose", "licence_spdx": "CC-BY-NC-SA-4.0", "attribution": "x", "approved_by": "x"})
    errs = DP.check_manifests(reg, p2, res, ck)
    assert any("not allowed" in e for e in errs) and any("both product and research" in e for e in errs)
    c2 = copy.deepcopy(ck); c2["checkpoints"].append({"id": "m1", "created": "2026-12-03", "code_commit": "abc", "environment": "product", "training_data": ["GRABMyo", "emg2pose"]})
    assert any("product checkpoint uses research-only" in e for e in DP.check_manifests(reg, prod, res, c2))
    r2 = copy.deepcopy(res); r2["datasets"][0]["usage"] = [{"date": "x"}]
    assert any("without a permission record" in e for e in DP.check_manifests(reg, prod, r2, ck))


def test_audit_helpers_and_causality():
    x = np.arange(24, dtype=float).reshape(4, 6)
    assert np.allclose(common_average(x).mean(1), 0)
    assert np.allclose(longitudinal_bipolar(x[:, :3], x[:, 3:]), -3)
    rng = np.random.default_rng(1); s = rng.normal(size=(4000, 2))
    y1 = causal_bandpass(s, 2048.0); s2 = s.copy(); s2[3000:] += 5.0       # change only the future
    y2 = causal_bandpass(s2, 2048.0)
    assert np.allclose(y1[:3000], y2[:3000])                               # output before t=3000 unaffected by the future


def test_audit_reproduces_m8_and_preserves_it():
    a = json.loads((ROOT / "web/samples/m9_grabmyo_audit.json").read_text())
    assert all(r["abs_diff"] < 1e-12 for r in a["m8_regression"].values())
    m8 = json.loads((ROOT / "web/samples/m8_grabmyo_baseline.json").read_text())
    assert abs(m8["results"]["wrist12"]["all8"]["P2_cross_day"]["trial_acc_mean"] - 0.744) < 1e-3   # M8 value unchanged
    v = a["variants"]
    assert v["bip6_causal"]["P2_cross_day_day29"]["trial_acc_participant_mean"] < v["mono12_M8"]["P2_cross_day_day29"]["trial_acc_participant_mean"]


def test_fixture_compare_acos_tolerance_is_narrow():
    from fixture_compare import diff
    assert diff({"c": {"normal_opposition_error_rad": 0.0}}, {"c": {"normal_opposition_error_rad": 2.1e-8}}) == []
    assert diff({"c": {"normal_opposition_error_rad": 0.0}}, {"c": {"normal_opposition_error_rad": 2e-7}}) != []
    assert diff({"c": {"patch_gap_m": 0.0}}, {"c": {"patch_gap_m": 2e-8}}) != []          # every other float keeps 1e-9
