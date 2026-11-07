"""Contracts for the v0.2 visualizer's pure numerical and data APIs."""
import json
import numpy as np
import pytest
from gesture_os.schema import FINGER_NAMES, JOINT_NAMES, LANDMARK_NAMES
from gesture_os.visualization import (
    VIEWER_SCHEMA, FINGER_CHAINS, JOINT_RANGES_DEG, WRIST_RANGES_DEG,
    pose_preset, make_hand_pose, export_pose_json, import_pose_json,
    validate_angles, frame_error_summary,
)


def test_presets_20_dof_valid_and_complete():
    assert len(JOINT_NAMES) == 20
    assert len(LANDMARK_NAMES) == 21
    assert len(FINGER_CHAINS) == len(FINGER_NAMES) == 5
    for name in ("Open", "Fist", "Point", "Pinch", "Spread"):
        q = pose_preset(name)
        pose = make_hand_pose(q)
        assert q.shape == (20,)
        assert pose.landmarks_m.shape == (21, 3)
        assert np.isfinite(pose.landmarks_m).all()
        assert pose.frame == "wrist"
        assert pose.source == "synthetic_visualizer_fk"


def test_json_roundtrip_radians_units_handedness():
    q = pose_preset("Pinch")
    w = np.deg2rad([12., -4.])
    blob = export_pose_json(q, w, "left")
    d = json.loads(blob)
    assert d["schema"] == VIEWER_SCHEMA
    assert d["is_measured_sensor_data"] is False
    assert d["units"] == {"positions": "m", "angles": "rad"}
    qq, ww, hand = import_pose_json(blob)
    np.testing.assert_allclose(qq, q)
    np.testing.assert_allclose(ww, w)
    assert hand == "left"


def test_reject_aggregate_json_and_bad_units():
    with pytest.raises(ValueError, match="aggregate evaluation report"):
        import_pose_json(json.dumps({"samples":120,"mpjpe_mm":{"mean":1.2}}))
    d = json.loads(export_pose_json(np.zeros(20), np.zeros(2), "right"))
    d["units"]["angles"] = "degrees"
    with pytest.raises(ValueError, match="meters and radians"):
        import_pose_json(json.dumps(d))


def test_unbounded_angle_rejected_in_ui():
    bad = np.zeros(20)
    bad[4] = np.deg2rad(170.)
    with pytest.raises(ValueError, match="index_mcp_flexion"):
        validate_angles(bad, np.zeros(2))
    assert len(JOINT_RANGES_DEG) == 20
    assert len(WRIST_RANGES_DEG) == 2


def test_mirrored_hand_bone_lengths_unchanged():
    q = pose_preset("Spread")
    left = make_hand_pose(q, handedness="left").landmarks_m
    right = make_hand_pose(q, handedness="right").landmarks_m
    np.testing.assert_allclose(left[:,0], -right[:,0])
    np.testing.assert_allclose(left[:,1:], right[:,1:])


def test_frame_error_summary_masks_mismatched_frames():
    ref = make_hand_pose(pose_preset("Fist"), timestamp_ns=123)
    pred = make_hand_pose(pose_preset("Fist"), timestamp_ns=123)
    stats = frame_error_summary(ref, pred)
    assert stats["landmark_error_mm"] == pytest.approx(0.0)
    assert stats["valid_landmark_count"] == 21
    pred.frame = "unverified_frame"
    with pytest.raises(ValueError, match="frame"):
        frame_error_summary(ref, pred)


def test_viewer_module_imports_without_launching_gui():
    from gesture_os.viewer import HandViewer
    assert HandViewer.__name__ == 'HandViewer'
