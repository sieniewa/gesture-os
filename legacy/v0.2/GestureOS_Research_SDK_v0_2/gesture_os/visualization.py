"""Pure, testable visualization/data helpers for the GOS-Hand-1 reference model.

No hardware input is implied. All angles are rad internally, degrees in UI.
The reference geometry and ROM limits are illustrative, not clinically validated.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
import numpy as np

from .kinematics import forward_kinematics, Geometry
from .schema import FINGER_NAMES, FINGERTIPS, JOINT_NAMES, LANDMARK_NAMES, HandPose

VIEWER_SCHEMA = "gos.visualizer.pose.v1"
FINGER_COLORS = {"thumb": "#eaa56c", "index": "#65c6e8", "middle": "#ae98ee", "ring": "#64d6a8", "little": "#ef8fa8"}
FINGER_CHAINS = {
    "thumb": (0, 1, 2, 3, 4),
    "index": (0, 5, 6, 7, 8),
    "middle": (0, 9, 10, 11, 12),
    "ring": (0, 13, 14, 15, 16),
    "little": (0, 17, 18, 19, 20),
}

# Do not confuse these UI slider bounds with measured anatomical joint limits.
JOINT_RANGES_DEG = tuple(
    ((-65.0, 65.0), (-45.0, 75.0), (0.0, 90.0), (0.0, 95.0))
    if finger == "thumb" else
    ((0.0, 105.0), (-30.0, 30.0), (0.0, 115.0), (0.0, 90.0))
    for finger in FINGER_NAMES
)
JOINT_RANGES_DEG = tuple(rng for block in JOINT_RANGES_DEG for rng in block)
WRIST_RANGES_DEG = ((-70.0, 70.0), (-30.0, 30.0))


def pose_preset(name: str) -> np.ndarray:
    """Return 20 joint angles in radians for a demonstrative pose.

    Does not simulate collisions or guarantee anatomically correct thumb contact.
    """
    q = np.zeros(20, dtype=float)
    if name == "Open":
        pass
    elif name == "Fist":
        q[0:4] = np.deg2rad([18, 30, 65, 55])
        for offset in (4, 8, 12, 16):
            q[offset:offset+4] = np.deg2rad([77, 0, 96, 63])
    elif name == "Point":
        q[0:4] = np.deg2rad([2, 10, 25, 10])
        for offset in (8, 12, 16):
            q[offset:offset+4] = np.deg2rad([75, 0, 90, 65])
    elif name == "Pinch":
        q[0:4] = np.deg2rad([30, 45, 60, 40])
        q[4:8] = np.deg2rad([40, -12, 65, 30])
        for offset in (8, 12, 16):
            q[offset:offset+4] = np.deg2rad([15, 0, 20, 10])
    elif name == "Spread":
        for i, v in enumerate([-23, -9, 9, 23]):
            q[4 + 4*i + 1] = np.deg2rad(v)
        q[0] = np.deg2rad(35)
    else:
        raise ValueError(f"Unknown preset: {name!r}")
    return q


def validate_angles(q_rad: Any, wrist_rad: Any, *, restrict_to_ui_ranges: bool = True) -> tuple[np.ndarray, np.ndarray]:
    q = np.asarray(q_rad, dtype=float)
    w = np.asarray(wrist_rad, dtype=float)
    if q.shape != (20,) or w.shape != (2,):
        raise ValueError("pose requires 20 hand angles and 2 wrist angles")
    if not np.all(np.isfinite(q)) or not np.all(np.isfinite(w)):
        raise ValueError("pose angles must be finite")
    if restrict_to_ui_ranges:
        q_deg, w_deg = np.rad2deg(q), np.rad2deg(w)
        for i, (val, (low, high)) in enumerate(zip(q_deg, JOINT_RANGES_DEG)):
            if not low-1e-6 <= val <= high+1e-6:
                raise ValueError(f"{JOINT_NAMES[i]} angle {val:.2f}° is outside viewer range [{low}, {high}]")
        for i, (val, (low, high)) in enumerate(zip(w_deg, WRIST_RANGES_DEG)):
            if not low-1e-6 <= val <= high+1e-6:
                raise ValueError(f"wrist angle {i} outside viewer range [{low}, {high}]")
    return q, w


def make_hand_pose(q_rad: Any, wrist_rad: Any = None, handedness: str = "right", timestamp_ns: int = 0) -> HandPose:
    if wrist_rad is None:
        wrist_rad = np.zeros(2, dtype=float)
    q, w = validate_angles(q_rad, wrist_rad)
    points = forward_kinematics(q, w, Geometry(), handedness)
    return HandPose.all_valid(int(timestamp_ns), handedness, "wrist", points, q,
                              source="synthetic_visualizer_fk", provenance="derived")


def export_pose_json(q_rad: Any, wrist_rad: Any, handedness: str) -> str:
    q, w = validate_angles(q_rad, wrist_rad)
    pose = make_hand_pose(q, w, handedness)
    d = {
        "schema": VIEWER_SCHEMA,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "handedness": handedness,
        "frame": "wrist",
        "units": {"positions": "m", "angles": "rad"},
        "source": "synthetic_visualizer_fk",
        "is_measured_sensor_data": False,
        "geometry": "GOS-Hand-1 illustrative defaults; not calibrated",
        "joint_names": list(JOINT_NAMES),
        "landmark_names": list(LANDMARK_NAMES),
        "joint_angles_rad": q.tolist(),
        "wrist_angles_rad": w.tolist(),
        "landmarks_m": pose.landmarks_m.tolist(),
        "landmark_valid": pose.landmark_valid.tolist(),
        "joint_valid": pose.joint_valid.tolist(),
    }
    return json.dumps(d, indent=2)


def import_pose_json(payload: str | bytes) -> tuple[np.ndarray, np.ndarray, str]:
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    if len(payload) > 500_000:
        raise ValueError("JSON file exceeds 500 KB")
    try:
        data = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("Invalid UTF-8 JSON document") from exc
    if not isinstance(data, dict) or data.get("schema") != VIEWER_SCHEMA:
        if isinstance(data, dict) and "mpjpe_mm" in data:
            raise ValueError("This is an aggregate evaluation report, not a pose. Open a canonical .npz sequence in the Dataset Explorer.")
        raise ValueError(f"Unsupported JSON schema: expected {VIEWER_SCHEMA!r}")
    if data.get("frame") != "wrist" or data.get("units") != {"positions": "m", "angles": "rad"}:
        raise ValueError("Pose must explicitly use the wrist frame, meters and radians")
    handedness = data.get("handedness")
    if handedness not in ("left", "right"):
        raise ValueError("Pose must specify left or right handedness")
    if data.get("joint_names") != list(JOINT_NAMES):
        raise ValueError("Pose joint ordering does not match GOS-Hand-1")
    q, w = validate_angles(data.get("joint_angles_rad"), data.get("wrist_angles_rad"))
    return q, w, handedness


def frame_error_summary(reference: HandPose, prediction: HandPose) -> dict:
    """Frame-safe and validity-mask-aware single-frame errors."""
    if (reference.frame != prediction.frame or reference.handedness != prediction.handedness or
            reference.timestamp_ns != prediction.timestamp_ns):
        raise ValueError("reference/prediction frame, hand and timestamp must match")
    valid = reference.landmark_valid & prediction.landmark_valid
    valid_tips = valid[np.asarray(FINGERTIPS)]
    err_mm = np.linalg.norm(reference.landmarks_m - prediction.landmarks_m, axis=1) * 1000
    valid_j = reference.joint_valid & prediction.joint_valid
    angle_deg = np.rad2deg(np.abs(reference.joint_angles_rad - prediction.joint_angles_rad))
    return {
        "landmark_error_mm": float(np.mean(err_mm[valid])) if np.any(valid) else None,
        "fingertip_error_mm": float(np.mean(err_mm[np.asarray(FINGERTIPS)][valid_tips])) if np.any(valid_tips) else None,
        "angle_mae_deg": float(np.mean(angle_deg[valid_j])) if np.any(valid_j) else None,
        "valid_landmark_count": int(np.count_nonzero(valid)),
        "valid_angle_count": int(np.count_nonzero(valid_j)),
    }
