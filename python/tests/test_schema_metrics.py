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
    expected_tip = 2 * 0.021 * math.sin(0.05)   # chord of DIP rotation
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
