"""Phase-A capture conversion on SYNTHETIC detections (R0; the real recording is pending — see docs/reports/m5-phase-a.md)."""
import numpy as np
import pytest
from scipy.spatial.transform import Rotation as Rot

from gesture_os import HandModel
from gesture_os.capture import detections_to_session, to_palm, NOT_OBSERVED_SINGLE_CAMERA
from gesture_os.reference_schema import validate


def _det(hand="right", n=30, seed=0):
    m = HandModel(); rng = np.random.default_rng(seed)
    R = Rot.from_rotvec([0.4, -1.1, 0.3]).as_matrix(); t = np.array([0.02, -0.01, 0.4])
    out = []
    for i in range(n):
        q = dict(m.preset("pinch")) if i % 2 else dict(m.preset("open"))
        L = m.forward(q, hand).landmarks @ R.T + t
        d = {"t_s": i / 30.0, "image_landmarks": rng.random((21, 3)).tolist(), "world_landmarks": L.tolist(), "handedness": hand, "score": 0.9}
        if i == 5:
            d.update(world_landmarks=None, image_landmarks=None, handedness=None)
        if i == 6:
            d["handedness"] = "left" if hand == "right" else "right"
        out.append(d)
    return out


ANN = [{"task": "open", "repetition": 1, "start_s": 0.0, "end_s": 0.45, "phase": "hold"},
       {"task": "pulp_pinch_index", "repetition": 1, "start_s": 0.5, "end_s": 1.0, "phase": "hold"}]
META = {"session_id": "PA-TEST", "participant_code": "P-SYN", "mediapipe_version": "test", "model_sha256": "0" * 64}


def test_session_valid_invalid_frames_kept_and_contact_is_instruction():
    s = detections_to_session(_det(), "right", ANN, META)
    assert validate(s) == []
    assert s["reference_source"]["evidence_level"] == "R1" and s["reference_source"]["not_observed"] == NOT_OBSERVED_SINGLE_CAMERA
    fr = [f for t in s["trials"] for f in t["frames"]]
    bad = [f for f in fr if not f["pose_valid"]]
    assert len(bad) == 2 and all(f["landmarks"] == [None] * 21 for f in bad)
    assert {f.get("invalid_reason") for f in bad} == {"no detection", "detected hand = left"}
    pinch = next(t for t in s["trials"] if t["task_label"] == "pulp_pinch_index")
    assert pinch["task"] == "pinch_pulp" and all(f["contact"]["method"] == "protocol_instruction" for f in pinch["frames"])
    with pytest.raises(ValueError):
        detections_to_session(_det(), "unknown", ANN, META)


def test_palm_frame_invariant_to_camera_pose_and_left_is_reflection():
    m = HandModel()
    L = m.forward(m.preset("pinch"), "right").landmarks
    R = Rot.from_rotvec([1.0, 0.2, -0.7]).as_matrix()
    assert np.allclose(to_palm(L @ R.T + [0.1, 0.2, 0.3], "right"), to_palm(L, "right"), atol=1e-12)
    Ll = m.forward(m.preset("pinch"), "left").landmarks
    assert np.allclose(to_palm(Ll @ R.T, "left"), to_palm(L, "right"), atol=1e-12)    # canonical right-hand coordinates
    P = to_palm(L, "right")
    assert np.allclose(P[0], 0) and P[9][1] > 0 and P[5][0] > P[17][0]
