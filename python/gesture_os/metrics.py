"""Evaluation metrics (reference definitions; mirrored in web/src/core/metrics.ts).

All metrics only use entries valid in BOTH reference and prediction; the number
of compared entries and the excluded entries are always reported.
  joint-angle MAE : mean |q_ref - q_pred| [rad] over joints valid in both
  MPJPE           : mean Euclidean landmark error [m], wrist-relative (both
                    poses translated so landmark 0 is the origin; no rotation alignment)
  fingertip error : MPJPE restricted to landmarks 4, 8, 12, 16, 20
Sequence aggregates pool all valid (frame, entry) pairs; frames with
tracking_valid = false in either stream are excluded and counted.
"""
from __future__ import annotations
import math
import numpy as np

from .kinematics import HandModel, FKResult
from .schema import PoseSequence

TIPS = [4, 8, 12, 16, 20]


def _val(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)


def joint_errors(ref: dict, pred: dict, joints: list[str]) -> dict[str, float | None]:
    out = {}
    for j in joints:
        a, b = _val(ref.get(j)), _val(pred.get(j))
        out[j] = None if a is None or b is None else abs(a - b)
    return out


def landmark_errors(ref: FKResult, pred: FKResult) -> np.ndarray:
    """Per-landmark wrist-relative error [m]; NaN where either is invalid."""
    a = ref.landmarks - ref.landmarks[0]
    b = pred.landmarks - pred.landmarks[0]
    e = np.linalg.norm(a - b, axis=1)
    e[~(ref.valid & pred.valid)] = np.nan
    return e


def _mean(xs):
    xs = [x for x in xs if x is not None and not math.isnan(x)]
    return (sum(xs) / len(xs), len(xs)) if xs else (None, 0)


def frame_metrics(model: HandModel, ref_q: dict, pred_q: dict, handedness="right", wrist_enabled=False,
                  calibration=None, pred_calibration=None) -> dict:
    joints = model.spec.joint_names if wrist_enabled else model.spec.finger_joint_names
    je = joint_errors(ref_q, pred_q, joints)
    fr = model.forward(ref_q, handedness, wrist_enabled, calibration)
    fp = model.forward(pred_q, handedness, wrist_enabled, pred_calibration or calibration)
    le = landmark_errors(fr, fp)
    mae, nj = _mean(je.values())
    mp, nl = _mean(list(le))
    ft, nt = _mean([le[i] for i in TIPS])
    return {"joint_mae_rad": mae, "n_joints": nj, "mpjpe_m": mp, "n_landmarks": nl,
            "fingertip_error_m": ft, "n_fingertips": nt,
            "per_joint_abs_err_rad": je, "per_landmark_err_m": [None if math.isnan(x) else float(x) for x in le]}


def evaluate_sequences(model: HandModel, ref: PoseSequence, pred: PoseSequence) -> dict:
    if len(ref.frames) != len(pred.frames):
        raise ValueError("reference and prediction must have the same number of frames")
    if ref.handedness != pred.handedness:
        raise ValueError("handedness mismatch between reference and prediction")
    wrist = ref.wrist_enabled and pred.wrist_enabled
    per_frame, je_all, le_all, te_all, excluded = [], [], [], [], 0
    for fr, fp in zip(ref.frames, pred.frames):
        if fr.t_ns != fp.t_ns:
            raise ValueError(f"timestamp mismatch {fr.t_ns} != {fp.t_ns}")
        if not (fr.tracking_valid and fp.tracking_valid):
            excluded += 1
            per_frame.append({"t_ns": fr.t_ns, "excluded": True})
            continue
        m = frame_metrics(model, fr.joints, fp.joints, ref.handedness, wrist, ref.calibration, pred.calibration)
        je_all += [v for v in m["per_joint_abs_err_rad"].values() if v is not None]
        le_all += [v for v in m["per_landmark_err_m"] if v is not None]
        te_all += [m["per_landmark_err_m"][i] for i in TIPS if m["per_landmark_err_m"][i] is not None]
        per_frame.append({"t_ns": fr.t_ns, "excluded": False, "joint_mae_rad": m["joint_mae_rad"],
                          "mpjpe_m": m["mpjpe_m"], "fingertip_error_m": m["fingertip_error_m"]})
    mae, nj = _mean(je_all)
    mp, nl = _mean(le_all)
    ft, nt = _mean(te_all)
    return {"aggregate": {"joint_mae_rad": mae, "n_joint_samples": nj, "mpjpe_m": mp, "n_landmark_samples": nl,
                          "fingertip_error_m": ft, "n_fingertip_samples": nt, "frames": len(ref.frames),
                          "frames_excluded": excluded},
            "data_kind": {"reference": ref.provenance.kind, "prediction": pred.provenance.kind},
            "per_frame": per_frame}
