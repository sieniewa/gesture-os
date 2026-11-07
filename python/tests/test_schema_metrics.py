import json, math, subprocess, sys
from pathlib import Path
import numpy as np
import pytest
from gesture_os import metrics, synthetic
from gesture_os.schema import PoseSequence, PoseFrame, Provenance, load_json, save_json, comparison_to_json
from gesture_os.adapters import MediaPipeLandmarkAdapter, CanonicalJSONAdapter

ROOT = Path(__file__).resolve().parents[2]


def test_roundtrip(tmp_path, model):
    seq = synthetic.preset_tour(model, frames_per_segment=3)
    save_json(seq, tmp_path / "s.json")
    back = load_json(tmp_path / "s.json")
    assert back.to_json() == seq.to_json()
    assert back.provenance.kind == "synthetic"


def test_schema_rejects_bad_units_and_kind():
    with pytest.raises(ValueError):
        Provenance(kind="made-up")
    d = {"schema": "gesture-os/pose-sequence@1", "units": {"length": "mm", "angle": "rad", "time": "ns"},
         "handedness": "right", "provenance": {"kind": "synthetic"}, "frames": []}
    with pytest.raises(ValueError):
        PoseSequence.from_json(d)


def test_metrics_identical_is_zero(model):
    q = model.preset("fist")
    m = metrics.frame_metrics(model, q, q)
    assert m["joint_mae_rad"] == 0 and m["mpjpe_m"] == pytest.approx(0, abs=1e-15)
    assert m["n_joints"] == 20 and m["n_landmarks"] == 21 and m["n_fingertips"] == 5


def test_metrics_known_offset(model):
    a = model.preset("neutral")
    b = dict(a, index_dip_flex=0.1)
    m = metrics.frame_metrics(model, a, b)
    assert m["joint_mae_rad"] == pytest.approx(0.1 / 20)
    expected_tip = 2 * 0.020 * math.sin(0.05)   # chord of DIP rotation (legacy index distal 0.020 m)
    assert m["per_landmark_err_m"][8] == pytest.approx(expected_tip, abs=1e-12)
    assert m["mpjpe_m"] == pytest.approx(expected_tip / 21, abs=1e-12)
    assert m["fingertip_error_m"] == pytest.approx(expected_tip / 5, abs=1e-12)


def test_metrics_exclude_missing(model):
    a = model.preset("point")
    b = dict(a, index_pip_flex=None)
    m = metrics.frame_metrics(model, a, b)
    assert m["n_joints"] == 19 and m["n_landmarks"] == 19 and m["n_fingertips"] == 4
    assert m["per_joint_abs_err_rad"]["index_pip_flex"] is None


def test_sequence_evaluation_counts(model):
    ref = synthetic.preset_tour(model, frames_per_segment=20)
    pred = synthetic.noisy_prediction(model, ref)
    ev = metrics.evaluate_sequences(model, ref, pred)
    agg = ev["aggregate"]
    assert agg["frames"] == len(ref.frames)
    assert agg["frames_excluded"] == sum(1 for f in pred.frames if not f.tracking_valid) > 0
    assert agg["joint_mae_rad"] > 0
    assert ev["data_kind"] == {"reference": "synthetic", "prediction": "synthetic"}


def test_mediapipe_adapter_marks_unavailable(tmp_path, model):
    p = tmp_path / "mp.json"
    p.write_text(json.dumps([{"t_ns": 0, "landmarks": [[0, 0, 0]] * 21}]))
    seq = MediaPipeLandmarkAdapter(model.joint_names).load(str(p))
    assert all(v is None for v in seq.frames[0].joints.values())
    assert set(seq.frames[0].status.values()) == {"unavailable"}
    assert not CanonicalJSONAdapter().can_load(str(p))


def test_fixtures_are_fresh():
    r = subprocess.run([sys.executable, str(ROOT / "python/tools/gen_fixtures.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


# ------------------------------------------------------------------ proposed GOS-Bench-1 v1
from gesture_os.metrics import percentile, pck_auc, procrustes_align, evaluate_benchmark
from gesture_os.rotations import rot


def _seq(model, qs, kind="synthetic", tracking=None, pid=None, sid=None):
    frames = [PoseFrame(t_ns=i * 1000, joints=dict(q), tracking_valid=(tracking[i] if tracking else True)) for i, q in enumerate(qs)]
    return PoseSequence(handedness="right", frames=frames, provenance=Provenance(kind=kind), participant_id=pid, session_id=sid)


def test_v1_excludes_wrist_from_mean(model):
    a = model.preset("neutral")
    b = dict(a, index_dip_flex=0.1)
    m = metrics.frame_metrics(model, a, b)
    tip = 2 * 0.020 * math.sin(0.05)
    assert m["v1"]["n_pairs"] == 20
    assert m["v1"]["mpjpe_root_relative_mm"] == pytest.approx(1000 * tip / 20, abs=1e-9)
    assert m["mpjpe_m"] == pytest.approx(tip / 21, abs=1e-12)          # legacy unchanged: 21 incl. wrist
    assert m["v1"]["per_finger_tip_err_mm"]["index"] == pytest.approx(1000 * tip, abs=1e-9)


def test_v1_identical_sequence_is_perfect(model):
    qs = [model.preset(p) for p in ("open", "fist", "pinch")]
    ev = metrics.evaluate_sequences(model, _seq(model, qs), _seq(model, qs))
    v1 = ev["v1"]
    assert v1["mpjpe_root_relative_mm"] == pytest.approx(0, abs=1e-12)
    assert all(v == 1.0 for v in v1["pck_conditional"].values())
    assert v1["pck_auc_conditional"] == pytest.approx(1.0)
    assert v1["coverage_landmarks"] == 1.0 and v1["coverage_joints"] == 1.0
    assert v1["pa_mpjpe_similarity_mm"] == pytest.approx(0, abs=1e-9)
    assert v1["mpjpe_rigid_aligned_mm"] == pytest.approx(0, abs=1e-9)
    assert all(v == pytest.approx(0, abs=1e-12) for v in v1["thumb_opposition_err_mm"].values())
    assert v1["counts"]["landmark_pairs"] == 60 and v1["status"].startswith("APPROVED")
    assert ev["metric_versions"] == {"legacy": "gos-handlab-legacy-v0", "v1": "gos-bench-1-v1"}


def test_v1_missing_predictions_reduce_coverage_not_error(model):
    q = model.preset("point")
    p = dict(q, pinky_dip_flex=None)
    ev = metrics.evaluate_sequences(model, _seq(model, [q]), _seq(model, [p]))
    v1 = ev["v1"]
    assert v1["counts"]["landmark_pairs"] == 19 and v1["counts"]["reference_landmarks"] == 20
    assert v1["coverage_landmarks"] == pytest.approx(19 / 20)
    assert v1["pck_conditional"]["5"] == 1.0
    assert v1["pck_end_to_end"]["5"] == pytest.approx(19 / 20)       # missing counts as failure end-to-end
    assert v1["fingertip_error_per_finger_mm"]["pinky"] is None
    assert v1["coverage_joints"] == pytest.approx(19 / 20)


def test_v1_prediction_tracking_invalid_counts_as_missing(model):
    qs = [model.preset("open"), model.preset("fist")]
    ev = metrics.evaluate_sequences(model, _seq(model, qs), _seq(model, qs, tracking=[True, False]))
    assert ev["aggregate"]["frames_excluded"] == 1                    # legacy: frame excluded
    assert ev["v1"]["coverage_landmarks"] == pytest.approx(0.5)       # v1: frame counted, predictions missing
    assert ev["v1"]["counts"]["frames_ref_valid"] == 2 and ev["v1"]["counts"]["frames_scored"] == 1
    ev2 = metrics.evaluate_sequences(model, _seq(model, qs, tracking=[True, False]), _seq(model, qs))
    assert ev2["v1"]["counts"]["frames_ref_valid"] == 1 and ev2["v1"]["coverage_landmarks"] == 1.0


def test_session_mean_is_mean_of_frame_means(model):
    a, b = model.preset("open"), model.preset("open")
    ref = _seq(model, [a, a, dict(a, index_pip_flex=None)])
    pred = _seq(model, [dict(b, index_dip_flex=0.2), b, b])
    ev = metrics.evaluate_sequences(model, ref, pred)
    fm = [r["v1_mpjpe_root_relative_mm"] for r in ev["per_frame"]]
    assert ev["v1"]["mpjpe_root_relative_mm"] == pytest.approx(sum(fm) / 3)
    assert ev["v1"]["mpjpe_root_relative_pooled_mm"] == pytest.approx(fm[0] * 20 / (20 + 20 + 18))


def test_percentile_matches_numpy():
    rng = np.random.default_rng(0)
    xs = list(rng.random(37))
    for q in (0, 5, 50, 95, 100):
        assert percentile(xs, q) == pytest.approx(float(np.percentile(xs, q)), abs=1e-15)
    assert percentile([], 50) is None


def test_pck_auc_bounds():
    assert pck_auc([0.0] * 5, 5) == pytest.approx(1.0)
    assert pck_auc([0.060] * 5, 5) == 0.0
    assert pck_auc([0.025], 1) == pytest.approx(25.5 / 50)   # step at 25 mm, trapezoid
    assert pck_auc([0.0], 2) == pytest.approx(0.5)


def test_procrustes_recovers_similarity_transform():
    rng = np.random.default_rng(2)
    X = rng.normal(size=(21, 3)) * 0.05
    R = rot("z", 0.7) @ rot("x", -0.3)
    Y = 1.3 * (R @ X.T).T + [0.1, -0.2, 0.05]
    assert np.allclose(procrustes_align(Y, X), X, atol=1e-12)
    assert procrustes_align(X[:2], X[:2]) is None


def test_benchmark_participant_macro_vs_pooled_micro(model):
    q = model.preset("open")
    bad = dict(q, index_dip_flex=0.5, middle_dip_flex=0.5)
    items = [
        {"participant_id": "P1", "session_id": "S1", "reference": _seq(model, [q] * 2), "prediction": _seq(model, [bad] * 2)},
        {"participant_id": "P2", "session_id": "S1", "reference": _seq(model, [q] * 18), "prediction": _seq(model, [q] * 18)},
    ]
    b = evaluate_benchmark(model, items)
    e1 = metrics.evaluate_sequences(model, items[0]["reference"], items[0]["prediction"])["v1"]["mpjpe_root_relative_mm"]
    assert b["primary_participant_macro"]["mpjpe_root_relative_mm"] == pytest.approx(e1 / 2)
    assert b["secondary_pooled_micro"]["mpjpe_root_relative_mm"] == pytest.approx(e1 * 2 / 20)
    assert b["counts"] == {"participants": 2, "sessions": 2, "landmark_pairs": 400}


def test_participant_session_ids_roundtrip(tmp_path, model):
    s = _seq(model, [model.preset("open")], pid="P7", sid="S3")
    save_json(s, tmp_path / "x.json")
    back = load_json(tmp_path / "x.json")
    assert back.participant_id == "P7" and back.session_id == "S3"


def test_rigid_vs_similarity_alignment():
    rng = np.random.default_rng(5)
    X = rng.normal(size=(21, 3)) * 0.05
    Y = 1.2 * (rot("y", 0.4) @ X.T).T + [0.03, 0.0, -0.02]
    sim = procrustes_align(Y, X, scale=True)
    rig = procrustes_align(Y, X, scale=False)
    assert np.allclose(sim, X, atol=1e-12)                       # similarity removes the 1.2 scale
    assert not np.allclose(rig, X, atol=1e-4)                    # rigid cannot remove scale
    Z = (rot("y", 0.4) @ X.T).T + [0.03, 0.0, -0.02]            # pure rigid motion
    assert np.allclose(procrustes_align(Z, X, scale=False), X, atol=1e-12)


def test_scaled_prediction_separates_metrics(model):
    q = model.preset("point")
    ref = _seq(model, [q]); pred = _seq(model, [q])
    pred.calibration = {"scale": 1.1}
    v1 = metrics.evaluate_sequences(model, ref, pred)["v1"]
    assert v1["mpjpe_root_relative_mm"] > 5                      # true scale error visible in primary metric
    assert v1["mpjpe_rigid_aligned_mm"] > 1                      # rigid fit cannot hide scale
    assert v1["pa_mpjpe_similarity_mm"] == pytest.approx(0, abs=1e-9)   # similarity fit hides it (diagnostic only)


def test_missing_wrist_reference_and_insufficient_alignment_points(model):
    q = dict(model.preset("open"), wrist_flex=0.0, wrist_dev=0.0)
    p = dict(q, wrist_flex=None)                                 # prediction: wrist DOF missing -> only landmark 0 valid
    ref = _seq(model, [q]); ref.wrist_enabled = True
    pred = _seq(model, [p]); pred.wrist_enabled = True
    v1 = metrics.evaluate_sequences(model, ref, pred)["v1"]
    assert v1["coverage_landmarks"] == 0.0 and v1["counts"]["landmark_pairs"] == 0
    assert v1["mpjpe_root_relative_mm"] is None
    assert v1["mpjpe_rigid_aligned_mm"] is None and v1["pa_mpjpe_similarity_mm"] is None   # < 3 points: no alignment
    assert v1["pck_end_to_end"]["25"] == 0.0 and v1["pck_conditional"]["25"] is None
    ref2 = _seq(model, [p]); ref2.wrist_enabled = True           # invalid ground truth: not counted against the model
    v1b = metrics.evaluate_sequences(model, ref2, ref)["v1"]
    assert v1b["counts"]["reference_landmarks"] == 0 and v1b["coverage_landmarks"] is None


def test_incompatible_model_frames_rejected(model):
    q = model.preset("open")
    a, b = _seq(model, [q]), _seq(model, [q])
    b.model = {"id": "some-other-model"}
    with pytest.raises(ValueError, match="incompatible"):
        metrics.evaluate_sequences(model, a, b)


def test_fixture_compare_tolerates_last_bit_noise_but_not_real_changes():
    sys.path.insert(0, str(ROOT / "python" / "tools"))
    from fixture_compare import same_json_text
    a = '{"x": [0.123456789012, 1], "s": "a", "b": true}'
    assert same_json_text(a, '{"x": [0.123456789013, 1], "s": "a", "b": true}') == []     # 1e-12 noise: fine
    assert same_json_text(a, '{"x": [0.1234568, 1], "s": "a", "b": true}')                 # real change: reported
    assert same_json_text(a, '{"x": [0.123456789012, 2], "s": "a", "b": true}')            # integer change
    assert same_json_text(a, '{"x": [0.123456789012, 1], "s": "b", "b": true}')            # string change
    assert same_json_text(a, '{"x": [0.123456789012], "s": "a", "b": true}')               # structure change
