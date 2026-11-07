"""Mask-aware, frame-safe pose evaluation. No comparisons across unknown frames."""
import numpy as np
from .schema import FINGERTIPS

def _summarize(values):
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return {'n': 0, 'mean': None, 'median': None, 'p95': None}
    return {'n': int(x.size), 'mean': float(np.mean(x)),
            'median': float(np.median(x)), 'p95': float(np.percentile(x,95))}

def evaluate_poses(reference, prediction):
    """Evaluate paired sequences of HandPose; report coverage and masked errors.

    Only valid reference AND prediction values contribute to error. Misaligned
    frame/timestamp/handedness raises, rather than silently transforming data.
    The caller must synchronize with a documented policy BEFORE evaluation.
    """
    if len(reference) != len(prediction):
        raise ValueError('unequal sequence lengths')
    xyz_errors, finger_errors, angle_errors = [], [], []
    per_finger = {f: [] for f in ('thumb','index','middle','ring','little')}
    total_valid_ref_landmarks = valid_both_landmarks = 0
    total_valid_ref_joints = valid_both_joints = 0
    for gt, pred in zip(reference,prediction):
        if gt.timestamp_ns != pred.timestamp_ns:
            raise ValueError('timestamps not synchronized')
        if gt.frame != pred.frame:
            raise ValueError(f'coordinate frame mismatch {gt.frame!r} vs {pred.frame!r}')
        if gt.handedness != pred.handedness:
            raise ValueError('handedness mismatch')
        valid_xyz = gt.landmark_valid & pred.landmark_valid
        total_valid_ref_landmarks += int(gt.landmark_valid.sum())
        valid_both_landmarks += int(valid_xyz.sum())
        d = np.linalg.norm(pred.landmarks_m - gt.landmarks_m, axis=1) * 1000
        xyz_errors.extend(d[valid_xyz])
        for finger, idx in zip(per_finger, FINGERTIPS):
            if valid_xyz[idx]:
                per_finger[finger].append(float(d[idx]))
                finger_errors.append(float(d[idx]))
        valid_q = gt.joint_valid & pred.joint_valid
        total_valid_ref_joints += int(gt.joint_valid.sum())
        valid_both_joints += int(valid_q.sum())
        dq = np.abs(pred.joint_angles_rad - gt.joint_angles_rad) * (180/np.pi)
        angle_errors.extend(dq[valid_q])
    return {
        'samples': len(reference),
        'mpjpe_mm': _summarize(xyz_errors),
        'fingertip_error_mm': _summarize(finger_errors),
        'joint_angle_mae_deg': _summarize(angle_errors),
        'per_fingertip_mm': {k: _summarize(v) for k,v in per_finger.items()},
        'coverage': {
            'landmarks_fraction': None if total_valid_ref_landmarks == 0 else valid_both_landmarks/total_valid_ref_landmarks,
            'joints_fraction': None if total_valid_ref_joints == 0 else valid_both_joints/total_valid_ref_joints,
        },
        'status': 'evaluated' if (xyz_errors or angle_errors) else 'no_valid_comparisons',
        'notes': 'Synthetic tests do not establish sensing accuracy. Error metrics exclude invalid reference/prediction pairs; coverage reports exclusions.'
    }
