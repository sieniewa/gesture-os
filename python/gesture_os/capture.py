"""Phase-A self-capture conversion (M5): single-camera MediaPipe hand landmarks -> gesture-os/reference-session@1 (R1).

What a single RGB camera + MediaPipe can and cannot give (recorded in every session):
  OBSERVED-BY-ESTIMATOR  2D image landmarks (normalised x, y) per frame; handedness label + score
  ESTIMATED (not observed) MediaPipe "world" landmarks: metric-scale 3D from a learned prior, origin near the hand centre,
                           camera-aligned axes. Relative depth, thumb axial rotation and contact-surface orientation are NOT
                           independently observed with one camera and are never presented as such.
  DERIVED                landmarks re-expressed in the GOS palm frame (wrist origin, +X radial, +Y distal, +Z palmar)
Frames without a detection of the requested hand are kept as invalid (landmarks null), never interpolated.
Task / repetition labels come from an operator annotation file (time windows); contact is the protocol instruction.
"""
from __future__ import annotations
import hashlib
import math
import numpy as np

CAPTURE_VERSION = "gos-capture@1"
TASKS = {"open": "neutral", "relaxed": "relaxed", "finger_flexion": "finger_flexion", "finger_spread": "finger_spread",
         "thumb_flexion": "custom", "thumb_palmar_abduction": "thumb_palmar_abduction", "pulp_pinch_index": "pinch_pulp",
         "pulp_pinch_middle": "pinch_pulp", "tip_pinch": "pinch_tip", "lateral_pinch": "pinch_lateral",
         "opposition_ring": "thumb_opposition", "opposition_little": "thumb_opposition"}
CONTACT = {"pulp_pinch_index": "pulp", "pulp_pinch_middle": "pulp", "tip_pinch": "tip", "lateral_pinch": "lateral",
           "opposition_ring": "pulp", "opposition_little": "pulp"}
NOT_OBSERVED_SINGLE_CAMERA = ["absolute and relative depth (z) beyond the estimator's learned prior", "thumb axial rotation",
                              "contact-surface orientation", "contact occurrence (only the protocol instruction is known)"]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def palm_frame_from_landmarks(L: np.ndarray, hand: str) -> np.ndarray:
    """Columns x (radial), y (distal), z (palmar) of the GOS palm frame from 21 landmarks; for a left hand the frame is the
    explicit reflection (det -1), so canonical right-hand coordinates result (never a rotation)."""
    o = L[0]
    y = L[9] - o; y /= np.linalg.norm(y)
    x = L[5] - L[17]; x -= np.dot(x, y) * y; x /= np.linalg.norm(x)        # little-finger MCP -> index MCP = radial
    z = np.cross(x, y)                                                      # right-handed construction: palmar for a right hand
    if hand == "left":
        z = -z                                                              # left hand: reflected frame (det -1)
    return np.column_stack([x, y, z])


def to_palm(L: np.ndarray, hand: str) -> np.ndarray:
    F = palm_frame_from_landmarks(L, hand)
    return (L - L[0]) @ F                                                   # coordinates in the (possibly reflected) frame


def label_frames(t_s: np.ndarray, annotations: list[dict]) -> list[dict | None]:
    """Annotation windows {task, repetition, start_s, end_s, phase?} -> per-frame label (None outside windows)."""
    out = []
    for t in t_s:
        lab = None
        for a in annotations:
            if a["start_s"] <= t <= a["end_s"]:
                lab = a
                break
        out.append(lab)
    return out


def detections_to_session(det: list[dict], hand: str, annotations: list[dict], meta: dict, max_hz: float | None = None) -> dict:
    """det: per video frame {t_s, image_landmarks (21x3) | None, world_landmarks (21x3) | None, handedness, score}.
    Builds trials per (task, repetition). Landmarks stored: estimator world landmarks re-expressed in the GOS palm frame
    (DERIVED from ESTIMATED 3D) with validity; image landmarks kept alongside (observed-by-estimator)."""
    if hand not in ("left", "right"):
        raise ValueError("hand must be stated explicitly (left/right)")
    t_s = np.array([d["t_s"] for d in det])
    labels = label_frames(t_s, annotations)
    trials, last = {}, {}
    for d, lab in zip(det, labels):
        if lab is None:
            continue
        key = (lab["task"], int(lab["repetition"]))
        if max_hz and key in last and d["t_s"] - last[key] < 1.0 / max_hz:
            continue
        last[key] = d["t_s"]
        tr = trials.setdefault(key, {"trial_id": f"{lab['task']}_r{lab['repetition']}", "task": TASKS.get(lab["task"], "custom"),
                                     "task_label": lab["task"], "hand": hand, "effort": "comfortable", "repetition": int(lab["repetition"]),
                                     "frames": []})
        ok = d.get("world_landmarks") is not None and d.get("handedness") == hand
        frame = {"t_ns": int(round(d["t_s"] * 1e9)), "pose_valid": bool(ok)}
        if ok:
            W = np.asarray(d["world_landmarks"], float)
            P = to_palm(W, hand)
            frame["landmarks"] = P.tolist()
            frame["landmark_valid"] = [True] * 21
            frame["image_landmarks_normalised"] = np.asarray(d["image_landmarks"], float).tolist()
            frame["detector_score"] = float(d.get("score", math.nan))
        else:
            frame["landmarks"] = [None] * 21
            frame["landmark_valid"] = [False] * 21
            frame["invalid_reason"] = "no detection" if d.get("world_landmarks") is None else f"detected hand = {d.get('handedness')}"
        if lab["task"] in CONTACT and lab.get("phase", "hold") == "hold":
            frame["contact"] = {"type": CONTACT[lab["task"]], "method": "protocol_instruction", "confidence": 0.5}
        tr["frames"].append(frame)
    return {
        "schema": "gesture-os/reference-session@1", "units": {"length": "m", "angle": "rad", "time": "ns"},
        "session": {"session_id": meta["session_id"], "participant_code": meta["participant_code"], "protocol_version": "pilot-capture-0.1",
                    "capture_tool": CAPTURE_VERSION, "phase": "A (developer only)"},
        "consent": {"status": "granted", "form_version": meta.get("consent_form_version", "developer self-capture"),
                    "retention_until": meta.get("retention_until", "end of M5 analysis"), "allows_sharing": False},
        "subject": {"dominant_hand": meta.get("dominant_hand", "unknown"), "hands_recorded": [hand]},
        "reference_source": {"kind": "monocular_markerless" if meta.get("n_cameras", 1) == 1 else "multiview_markerless", "evidence_level": "R1",
                             "system": f"MediaPipe Hand Landmarker {meta.get('mediapipe_version')} model sha256 {meta.get('model_sha256')}",
                             "landmark_definition": "mediapipe-21",
                             "coordinate_frame": {"description": "GOS palm frame derived from estimator world landmarks (wrist origin, +X radial, +Y distal, +Z palmar; left hand reflected)",
                                                  "handedness_of_axes": "right-handed"},
                             "calibration": {"camera": meta.get("camera", {}), "scale_reference": meta.get("scale_reference"),
                                             "note": "metric scale comes from the estimator prior unless a calibrated scale reference is applied"},
                             "not_observed": NOT_OBSERVED_SINGLE_CAMERA, "video_sha256": meta.get("video_sha256"),
                             "video_retained": meta.get("video_retained", False)},
        "trials": [trials[k] for k in sorted(trials)],
    }


def run_mediapipe(video_path: str, model_path: str, max_frames: int | None = None) -> list[dict]:
    """Run the MediaPipe Hand Landmarker (VIDEO mode) over a video. Requires mediapipe + opencv (not CI dependencies)."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    opts = vision.HandLandmarkerOptions(base_options=BaseOptions(model_asset_path=model_path), running_mode=vision.RunningMode.VIDEO,
                                        num_hands=1)
    out = []
    cap = cv2.VideoCapture(video_path)
    with vision.HandLandmarker.create_from_options(opts) as lm:
        i = 0
        while True:
            ok, img = cap.read()
            if not ok or (max_frames and i >= max_frames):
                break
            t_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB)), int(t_ms))
            d = {"t_s": t_ms / 1000.0, "image_landmarks": None, "world_landmarks": None, "handedness": None, "score": None}
            if r.hand_landmarks:
                d["image_landmarks"] = [[p.x, p.y, p.z] for p in r.hand_landmarks[0]]
                d["world_landmarks"] = [[p.x, p.y, p.z] for p in r.hand_world_landmarks[0]]
                h = r.handedness[0][0]
                # MediaPipe labels assume a mirrored (selfie) image; the caller states whether the video is mirrored
                d["handedness_raw"], d["score"] = h.category_name.lower(), float(h.score)
            out.append(d)
            i += 1
    cap.release()
    return out
