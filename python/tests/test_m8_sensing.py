"""M8 sensing-feasibility tooling: traceability validation, scoring/sensitivity, EMG baseline primitives, ring observability."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.sensing import scoring as S  # noqa: E402
from gesture_os.sensing.emg_baseline import ShrinkLDA, td_features, windows, majority  # noqa: E402

A = json.loads((ROOT / "research/m8/assessment.json").read_text())
E = json.loads((ROOT / "research/m8/evidence.json").read_text())


def test_assessment_is_traceable():
    assert S.validate(A, E) == []
    ids = [s["id"] for s in E["sources"]]
    assert len(ids) == len(set(ids))
    for s in E["sources"]:
        assert s["verification"] in E["verification_levels"] and s["url"] and "licence_data" in s
        for c in s.get("claims", []):
            assert c["type"] in E["claim_types"]


@pytest.mark.parametrize("mutate,needle", [
    (lambda a: a["architectures"]["sEMG_band"]["scores"]["gesture"].update(evidence=["NOPE"]), "unknown evidence"),
    (lambda a: a["architectures"]["sEMG_band"]["scores"]["gesture"].update(range=[4, 5], v=3), "range"),
    (lambda a: a["architectures"]["sEMG_band"]["scores"]["gesture"].update(evidence=[], type="measured_fact"), "without evidence"),
    (lambda a: a["weight_profiles"]["V1_controller"].update(gesture=0.9), "sum to 1"),
    (lambda a: a["architectures"]["EIT_band"]["scores"]["cost"].update(type="vibes"), "claim type"),
])
def test_validation_catches_errors(mutate, needle):
    a = copy.deepcopy(A); mutate(a)
    assert any(needle in e for e in S.validate(a, E))


def test_scoring_and_sensitivity():
    archs, crit, V, LO, HI = S.matrices(A)
    w = np.array([A["weight_profiles"]["Equal"][c] for c in crit])
    assert np.allclose(S.weighted(V, w), V.mean(1), atol=1e-3)
    r = S.ranks(np.array([1.0, 3.0, 2.0]))
    assert r.tolist() == [3, 1, 2]
    s1 = S.sensitivity(V, LO, HI, w, n=300, seed=3); s2 = S.sensitivity(V, LO, HI, w, n=300, seed=3)
    assert np.allclose(s1["p_first"], s2["p_first"]) and abs(s1["p_first"].sum() - 1) < 1e-9 and abs(s1["p_top2"].sum() - 2) < 1e-9
    fixed = S.sensitivity(V, LO, HI, w, n=50, vary_scores=False, vary_weights=False)
    assert fixed["p_first"][int(np.argmax(S.weighted(V, w)))] == 1.0


def test_emg_baseline_primitives():
    rng = np.random.default_rng(0); fs = 1000.0
    x = rng.normal(size=(5000, 3)); W = windows(x, fs, 0.2, 0.1, 0.5)
    assert W.shape == (44, 200, 3) and td_features(W).shape == (44, 15)
    X = np.concatenate([rng.normal(0, 1, (200, 4)), rng.normal(3, 1, (200, 4))]); y = np.repeat([1, 2], 200)
    assert np.mean(ShrinkLDA().fit(X, y).predict(X) == y) > 0.95
    ids, dec = majority(np.array([1, 1, 2, 2, 2, 1]), np.array([0, 0, 0, 1, 1, 1]))
    assert ids.tolist() == [0, 1] and dec.tolist() == [1, 2]


def test_wfdb_format16_reader(tmp_path):
    from m8_grabmyo_baseline import read_record
    raw = (np.arange(20).reshape(10, 2) - 5).astype("<i2")
    raw.tofile(tmp_path / "r.dat")
    (tmp_path / "r.hea").write_text("r 2 2048 10\nr.dat 16 200(1)/mV 16 0 0 0 0 W1\nr.dat 16 100/mV 16 0 0 0 0 F1\n")
    x, names = read_record(tmp_path / "r")
    assert names == ["W1", "F1"] and np.allclose(x[:, 0], (raw[:, 0] - 1) / 200) and np.allclose(x[:, 1], raw[:, 1] / 100)


def test_ring_observability_physics():
    import m8_ring_observability as R
    v = R.analyse([("index", "proximal")], "EM5", False, "neutral")
    assert set(v["identifiable"]) == {"index_mcp_flex", "index_mcp_abd", "wrist_flex", "wrist_dev"}
    for f in R.FINGER:
        v = R.analyse([(f, "proximal")], "EM5", True, "fist")
        assert not any(j.endswith(("pip_flex", "dip_flex")) or j == "thumb_ip_flex" for j in v["identifiable"]), (f, v)


def test_committed_outputs_consistent():
    g = json.loads((ROOT / "web/samples/m8_grabmyo_baseline.json").read_text())
    for ch in ("wrist12", "wrist6"):
        r = g["results"][ch]["all8"]
        assert r["P1_within_day"]["trial_acc_mean"] > r["P2_cross_day"]["trial_acc_mean"] < r["P3_cross_day_plus1"]["trial_acc_mean"]
        assert r["P4_cross_user"]["trial_acc_mean"] > g["chance"]["all8"]
    sc = json.loads((ROOT / "web/samples/m8_sensing_scores.json").read_text())
    assert set(sc["profiles"]) == set(A["weight_profiles"]) and set(sc["architectures"]) == set(A["architectures"])
    ro = json.loads((ROOT / "web/samples/m8_ring_observability.json").read_text())
    assert all(not any(j.endswith(("pip_flex", "dip_flex")) or j == "thumb_ip_flex" for j in v["identifiable_at_all_poses"])
               for k, v in ro["results"].items() if "middle_phalanx" not in k)
