"""Evaluation metrics — reference definitions (mirrored in web/src/core/metrics.ts).

Two VERSIONED metric sets are computed side by side; neither overwrites the other.

LEGACY_V0  "gos-handlab-legacy-v0"  (backward comparison with earlier SDK results)
  joint-angle MAE : mean |q_ref - q_pred| [rad] over joints valid in both
  MPJPE           : wrist-relative landmark error [m], ALL 21 landmarks (wrist included, error 0), pooled
  fingertip error : pooled over landmarks 4, 8, 12, 16, 20
  frames with tracking_valid = false in EITHER stream are excluded.

BENCH_V1   "gos-bench-1-v1"  -- APPROVED in the M1 review (2026-11-07). PCK / PCK-AUC are diagnostics without
           acceptance thresholds. Report fields ending in _mm are millimetres (internal computation in metres).
  error_j = ||(pred_j - pred_wrist) - (ref_j - ref_wrist)||, j = 1..20 (wrist excluded), no rotation/scale fit.
  Requires a valid wrist in both streams. Frames with invalid REFERENCE tracking are excluded; invalid PREDICTION
  tracking counts as missing predictions (coverage / end-to-end PCK failures). Missing predictions are never
  scored as zero error.
  mpjpe_root_relative_mm (PRIMARY): frame mean over valid pairs -> session mean of frame means
                    (-> participant mean -> cohort macro mean, see evaluate_benchmark)
  pooled MPJPE    : micro mean over all valid pairs (secondary)
  median / P95    : over all valid pairs (numpy 'linear' percentile)
  PCK@t           : conditional = pairs with err <= t / valid pairs;
                    end-to-end  = pairs with err <= t / valid reference landmarks; t in PCK_THRESHOLDS_MM
  PCK-AUC         : trapezoid mean of PCK over 0..50 mm in 1 mm steps (both variants)
  coverage        : valid pairs / valid reference landmarks (and the same for joints)
  mpjpe_rigid_aligned_mm  : DIAGNOSTIC. Rigid Kabsch fit (rotation + translation, NO scale) of prediction onto reference
                            using all common valid landmarks 0..20 (>= 3 required), error over 1..20, frame -> session mean.
  pa_mpjpe_similarity_mm  : DIAGNOSTIC. Same, but similarity fit (rotation + translation + scale).
  Aligned metrics must not be used to judge accuracy that depends on true orientation or scale.
  bone-length     : std over frames of each predicted skeleton-edge length [m] (trivially ~0 for FK-generated poses)
  thumb opposition: | |p4 - p_tip|_pred - |p4 - p_tip|_ref |  for index, middle, ring, little tips
Not implemented (need annotations or timing data): temporal jitter, latency, finger identification accuracy,
cross-session degradation, uncertainty calibration.
"""
from __future__ import annotations
import math
from collections import defaultdict
import numpy as np

from .kinematics import HandModel, FKResult
from .schema import PoseSequence

TIPS = [4, 8, 12, 16, 20]
TIP_NAMES = ["thumb", "index", "middle", "ring", "pinky"]
NON_WRIST = list(range(1, 21))
PCK_THRESHOLDS_MM = [5, 10, 20, 25]
AUC_MAX_MM = 50
LEGACY_V0 = "gos-handlab-legacy-v0"
BENCH_V1 = "gos-bench-1-v1"
V1_STATUS = "APPROVED (M1 review 2026-11-07); PCK/PCK-AUC diagnostic only, no acceptance thresholds"
MM = 1000.0
NOT_IMPLEMENTED = ["temporal_jitter", "latency", "finger_identification_accuracy",
                   "cross_session_degradation", "uncertainty_calibration"]


def _val(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)


def _mean(xs):
    xs = [x for x in xs if x is not None and not math.isnan(x)]
    return (sum(xs) / len(xs), len(xs)) if xs else (None, 0)


def _mm(v):
    return None if v is None else v * MM


def percentile(xs, q: float):
    """numpy-compatible 'linear' percentile (q in 0..100); None for empty input."""
    v = sorted(xs)
    if not v:
        return None
    pos = (len(v) - 1) * q / 100.0
    lo = math.floor(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def pck_auc(errors_m, denom: int, max_mm=AUC_MAX_MM):
    """Trapezoid mean of PCK(t) for t = 0..max_mm (1 mm steps); PCK = count(err <= t) / denom."""
    if denom == 0:
        return None
    mm = [e * 1000.0 for e in errors_m]
    ys = [sum(1 for e in mm if e <= t) / denom for t in range(max_mm + 1)]
    return sum((ys[i] + ys[i + 1]) / 2 for i in range(max_mm)) / max_mm


def procrustes_align(src: np.ndarray, dst: np.ndarray, scale: bool = True) -> np.ndarray | None:
    """Least-squares alignment of src onto dst (Umeyama). scale=True: similarity; scale=False: rigid (Kabsch).
    Returns transformed src, or None with fewer than 3 points or degenerate spread."""
    if len(src) < 3:
        return None
    mu_s, mu_d = src.mean(0), dst.mean(0)
    a, b = src - mu_s, dst - mu_d
    var = (a ** 2).sum()
    if var < 1e-18:
        return None
    U, S, Vt = np.linalg.svd(b.T @ a)
    d = np.sign(np.linalg.det(U @ Vt)) or 1.0
    D = np.diag([1.0, 1.0, d])
    R = U @ D @ Vt
    s = (S * np.diag(D)).sum() / var if scale else 1.0
    return (s * (R @ a.T)).T + mu_d


# ------------------------------------------------------------------------------------------------ per frame
def joint_errors(ref: dict, pred: dict, joints: list[str]) -> dict[str, float | None]:
    out = {}
    for j in joints:
        a, b = _val(ref.get(j)), _val(pred.get(j))
        out[j] = None if a is None or b is None else abs(a - b)
    return out


def landmark_errors(ref: FKResult, pred: FKResult) -> np.ndarray:
    """Per-landmark wrist-relative error [m]; NaN where either is invalid (or either wrist invalid)."""
    a = ref.landmarks - ref.landmarks[0]
    b = pred.landmarks - pred.landmarks[0]
    e = np.linalg.norm(a - b, axis=1)
    e[~(ref.valid & pred.valid)] = np.nan
    if not (ref.valid[0] and pred.valid[0]):
        e[:] = np.nan
    return e


def _aligned_frame(fr: FKResult, fp: FKResult, scale: bool):
    common = [i for i in range(21) if fr.valid[i] and fp.valid[i]]
    aligned = procrustes_align(fp.landmarks[common], fr.landmarks[common], scale=scale)
    if aligned is None:
        return None
    errs = [float(np.linalg.norm(aligned[k] - fr.landmarks[i])) for k, i in enumerate(common) if i != 0]
    return _mean(errs)[0]


def _thumb_opposition(fr: FKResult, fp: FKResult) -> dict[str, float | None]:
    out = {}
    for name, t in zip(TIP_NAMES[1:], TIPS[1:]):
        if fr.valid[4] and fr.valid[t] and fp.valid[4] and fp.valid[t]:
            out[name] = abs(float(np.linalg.norm(fp.landmarks[4] - fp.landmarks[t]))
                            - float(np.linalg.norm(fr.landmarks[4] - fr.landmarks[t])))
        else:
            out[name] = None
    return out


def frame_metrics(model: HandModel, ref_q: dict, pred_q: dict, handedness="right", wrist_enabled=False,
                  calibration=None, pred_calibration=None) -> dict:
    """Single-frame metrics (both tracking flags assumed valid). Legacy keys + 'v1' sub-dict."""
    joints = model.spec.joint_names if wrist_enabled else model.spec.finger_joint_names
    je = joint_errors(ref_q, pred_q, joints)
    fr = model.forward(ref_q, handedness, wrist_enabled, calibration)
    fp = model.forward(pred_q, handedness, wrist_enabled, pred_calibration or calibration)
    le = landmark_errors(fr, fp)
    mae, nj = _mean(je.values())
    mp, nl = _mean(list(le))
    ft, nt = _mean([le[i] for i in TIPS])
    v1_pairs = [float(le[i]) for i in NON_WRIST if not math.isnan(le[i])]
    v1, nv1 = _mean(v1_pairs)
    return {"joint_mae_rad": mae, "n_joints": nj, "mpjpe_m": mp, "n_landmarks": nl,
            "fingertip_error_m": ft, "n_fingertips": nt,
            "per_joint_abs_err_rad": je, "per_landmark_err_m": [None if math.isnan(x) else float(x) for x in le],
            "v1": {"mpjpe_root_relative_mm": _mm(v1), "n_pairs": nv1,
                   "mpjpe_rigid_aligned_mm": _mm(_aligned_frame(fr, fp, False)),
                   "pa_mpjpe_similarity_mm": _mm(_aligned_frame(fr, fp, True)),
                   "per_finger_tip_err_mm": {n: (None if math.isnan(le[t]) else float(le[t]) * MM) for n, t in zip(TIP_NAMES, TIPS)},
                   "thumb_opposition_err_mm": {k: _mm(v) for k, v in _thumb_opposition(fr, fp).items()}}}


# --------------------------------------------------------------------------------------------- per session
def evaluate_sequences(model: HandModel, ref: PoseSequence, pred: PoseSequence, return_samples: bool = False) -> dict:
    if len(ref.frames) != len(pred.frames):
        raise ValueError("reference and prediction must have the same number of frames")
    if ref.handedness != pred.handedness:
        raise ValueError("handedness mismatch between reference and prediction")
    rc, pc = (ref.joint_conventions or {}).get("mcp_abd"), (pred.joint_conventions or {}).get("mcp_abd")
    if rc != pc:
        raise ValueError(f"MCP abduction conventions differ ({rc} vs {pc}); convert explicitly with gesture_os.conventions")
    rid, pid = (ref.model or {}).get("id"), (pred.model or {}).get("id")
    if rid and pid and rid != pid:
        raise ValueError(f"incompatible model/frame definitions: {rid!r} vs {pid!r}")
    wrist = ref.wrist_enabled and pred.wrist_enabled
    joints = model.spec.joint_names if wrist else model.spec.finger_joint_names
    edges = model.spec.edges

    # legacy accumulators
    je_all, le_all, te_all, excluded = [], [], [], 0
    # v1 accumulators
    pairs, frame_means, pa_means, rigid_means = [], [], [], []
    tip_pairs = defaultdict(list)
    opp = defaultdict(list)
    joint_pairs = defaultdict(list)
    n_ref_lm = n_ref_joint = n_joint_pairs = 0
    v1_frames_ref_valid = 0
    bone = defaultdict(list)
    per_frame = []

    for fr_, fp_ in zip(ref.frames, pred.frames):
        if fr_.t_ns != fp_.t_ns:
            raise ValueError(f"timestamp mismatch {fr_.t_ns} != {fp_.t_ns}")
        row = {"t_ns": fr_.t_ns}
        fr = model.forward(fr_.joints, ref.handedness, wrist, ref.calibration)
        fp = model.forward(fp_.joints, ref.handedness, wrist, pred.calibration or ref.calibration)

        # ---- legacy v0 (unchanged definition)
        if fr_.tracking_valid and fp_.tracking_valid:
            m = frame_metrics(model, fr_.joints, fp_.joints, ref.handedness, wrist, ref.calibration, pred.calibration)
            je_all += [v for v in m["per_joint_abs_err_rad"].values() if v is not None]
            le_all += [v for v in m["per_landmark_err_m"] if v is not None]
            te_all += [m["per_landmark_err_m"][i] for i in TIPS if m["per_landmark_err_m"][i] is not None]
            row.update(excluded=False, joint_mae_rad=m["joint_mae_rad"], mpjpe_m=m["mpjpe_m"],
                       fingertip_error_m=m["fingertip_error_m"])
        else:
            excluded += 1
            row["excluded"] = True

        # ---- proposed v1
        if not fr_.tracking_valid or not fr.valid[0]:
            row["v1_excluded"] = True
            per_frame.append(row)
            continue
        v1_frames_ref_valid += 1
        ref_lm = [i for i in NON_WRIST if fr.valid[i]]
        n_ref_lm += len(ref_lm)
        pred_ok = fp_.tracking_valid and fp.valid[0]
        ref_joints = [j for j in joints if _val(fr_.joints.get(j)) is not None]
        n_ref_joint += len(ref_joints)
        frame_pairs = []
        if pred_ok:
            le = landmark_errors(fr, fp)
            for i in ref_lm:
                if fp.valid[i]:
                    e = float(le[i])
                    frame_pairs.append(e)
                    if i in TIPS:
                        tip_pairs[TIP_NAMES[TIPS.index(i)]].append(e)
            for j in ref_joints:
                b = _val(fp_.joints.get(j))
                if b is not None:
                    joint_pairs[j].append(abs(float(fr_.joints[j]) - b))
                    n_joint_pairs += 1
            pa = _aligned_frame(fr, fp, True)
            if pa is not None:
                pa_means.append(pa)
            rg = _aligned_frame(fr, fp, False)
            if rg is not None:
                rigid_means.append(rg)
            for name, v in _thumb_opposition(fr, fp).items():
                if v is not None:
                    opp[name].append(v)
            for a, b in edges:
                if fp.valid[a] and fp.valid[b]:
                    bone[(a, b)].append(float(np.linalg.norm(fp.landmarks[a] - fp.landmarks[b])))
        pairs += frame_pairs
        fm = _mean(frame_pairs)[0]
        if fm is not None:
            frame_means.append(fm)
        row.update(v1_excluded=False, v1_mpjpe_root_relative_mm=_mm(fm), v1_n_pairs=len(frame_pairs), v1_n_ref=len(ref_lm))
        per_frame.append(row)

    mae, nj = _mean(je_all)
    mp, nl = _mean(le_all)
    ft, nt = _mean(te_all)
    all_joint_errs = [e for j in joints for e in joint_pairs[j]]
    tip_all = [e for n in TIP_NAMES for e in tip_pairs[n]]
    bone_std = {f"{a}-{b}": float(np.std(v)) for (a, b), v in bone.items() if len(v) > 1}
    v1 = {
        "status": V1_STATUS,
        "mpjpe_root_relative_mm": _mm(_mean(frame_means)[0]),
        "mpjpe_root_relative_pooled_mm": _mm(_mean(pairs)[0]),
        "mpjpe_root_relative_median_mm": _mm(percentile(pairs, 50)),
        "mpjpe_root_relative_p95_mm": _mm(percentile(pairs, 95)),
        "mpjpe_rigid_aligned_mm": _mm(_mean(rigid_means)[0]),
        "pa_mpjpe_similarity_mm": _mm(_mean(pa_means)[0]),
        "pck_conditional": {str(t): (sum(1 for e in pairs if e * 1000 <= t) / len(pairs) if pairs else None) for t in PCK_THRESHOLDS_MM},
        "pck_end_to_end": {str(t): (sum(1 for e in pairs if e * 1000 <= t) / n_ref_lm if n_ref_lm else None) for t in PCK_THRESHOLDS_MM},
        "pck_auc_conditional": pck_auc(pairs, len(pairs)), "pck_auc_end_to_end": pck_auc(pairs, n_ref_lm),
        "coverage_landmarks": (len(pairs) / n_ref_lm if n_ref_lm else None),
        "coverage_joints": (n_joint_pairs / n_ref_joint if n_ref_joint else None),
        "fingertip_error_mm": _mm(_mean(tip_all)[0]),
        "fingertip_error_per_finger_mm": {n: _mm(_mean(tip_pairs[n])[0]) for n in TIP_NAMES},
        "joint_mae_rad": _mean(all_joint_errs)[0],
        "joint_mae_per_joint_rad": {j: _mean(joint_pairs[j])[0] for j in joints},
        "bone_length_std_max_mm": _mm(max(bone_std.values()) if bone_std else None),
        "thumb_opposition_err_mm": {n: _mm(_mean(opp[n])[0]) for n in TIP_NAMES[1:]},
        "counts": {"frames": len(ref.frames), "frames_ref_valid": v1_frames_ref_valid, "frames_scored": len(frame_means),
                   "landmark_pairs": len(pairs), "reference_landmarks": n_ref_lm,
                   "joint_pairs": n_joint_pairs, "reference_joints": n_ref_joint},
        "not_implemented": NOT_IMPLEMENTED,
    }
    out = {"metric_versions": {"legacy": LEGACY_V0, "v1": BENCH_V1},
           "aggregate": {"joint_mae_rad": mae, "n_joint_samples": nj, "mpjpe_m": mp, "n_landmark_samples": nl,
                         "fingertip_error_m": ft, "n_fingertip_samples": nt, "frames": len(ref.frames),
                         "frames_excluded": excluded},
           "v1": v1,
           "data_kind": {"reference": ref.provenance.kind, "prediction": pred.provenance.kind},
           "per_frame": per_frame}
    if return_samples:
        out["_samples"] = {"pairs": pairs, "tip_pairs": tip_all, "joint_errs": all_joint_errs, "n_ref_lm": n_ref_lm}
    return out


# ------------------------------------------------------------------------------------------- multi-session
def evaluate_benchmark(model: HandModel, items: list[dict]) -> dict:
    """items: [{"participant_id", "session_id", "reference": PoseSequence, "prediction": PoseSequence}, ...]
    Hierarchy (PROPOSED v1): frame -> session -> participant -> cohort macro mean (primary);
    pooled micro mean over all pairs (secondary)."""
    sessions = []
    by_participant = defaultdict(list)
    all_pairs, all_tips, all_joint, n_ref = [], [], [], 0
    kinds = set()
    for it in items:
        ev = evaluate_sequences(model, it["reference"], it["prediction"], return_samples=True)
        s = ev["_samples"]
        all_pairs += s["pairs"]; all_tips += s["tip_pairs"]; all_joint += s["joint_errs"]; n_ref += s["n_ref_lm"]
        kinds.add((ev["data_kind"]["reference"], ev["data_kind"]["prediction"]))
        rec = {"participant_id": it["participant_id"], "session_id": it["session_id"],
               "mpjpe_root_relative_mm": ev["v1"]["mpjpe_root_relative_mm"], "fingertip_error_mm": ev["v1"]["fingertip_error_mm"],
               "joint_mae_rad": ev["v1"]["joint_mae_rad"], "coverage_landmarks": ev["v1"]["coverage_landmarks"]}
        sessions.append(rec)
        by_participant[it["participant_id"]].append(rec)
    participants = []
    for pid, recs in by_participant.items():
        participants.append({"participant_id": pid, "sessions": len(recs),
                             **{k: _mean([r[k] for r in recs])[0] for k in ("mpjpe_root_relative_mm", "fingertip_error_mm", "joint_mae_rad")}})
    macro = {k: _mean([p[k] for p in participants])[0] for k in ("mpjpe_root_relative_mm", "fingertip_error_mm", "joint_mae_rad")}
    return {"metric_version": BENCH_V1, "status": V1_STATUS,
            "data_kinds": sorted(kinds),
            "primary_participant_macro": macro,
            "secondary_pooled_micro": {"mpjpe_root_relative_mm": _mm(_mean(all_pairs)[0]), "fingertip_error_mm": _mm(_mean(all_tips)[0]),
                                       "joint_mae_rad": _mean(all_joint)[0],
                                       "mpjpe_root_relative_median_mm": _mm(percentile(all_pairs, 50)),
                                       "mpjpe_root_relative_p95_mm": _mm(percentile(all_pairs, 95)),
                                       "coverage_landmarks": (len(all_pairs) / n_ref if n_ref else None)},
            "counts": {"participants": len(participants), "sessions": len(sessions), "landmark_pairs": len(all_pairs)},
            "participants": participants, "sessions": sessions}
