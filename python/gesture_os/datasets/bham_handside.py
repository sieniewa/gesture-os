"""BHaM recorded-hand adjudication (bham-handside@1, M7).

WHY: M6 inferred the hand side from a motion cue that compared task-trial marker positions with the STATIC trial's palm
frame. The hand is re-positioned between trials, so that cue measured a global displacement, not palmar motion, and its
sign was arbitrary (12/28 "left"). M7 replaces it with an explicit evidence hierarchy.

EVIDENCE HIERARCHY (highest first)
  E1 explicit record  : a per-recording hand-side field. NONE exists in the files inspected (HDF5 participant/task attributes,
                        DataHeaderDictionary.xlsx, BiomechanicsCollectionNotes.pdf). Documentary context only: Demographics.csv
                        Dominant_Hand and the publication protocol (dominant arm, per the M7 directive). Dominance is reported
                        alongside, never substituted for the recorded side.
  E2 anatomical label arrangement in the ORIGINAL (unprocessed Vicon) export, independent of any chirality convention of ours:
        E2a torso label side: the arm (elbow-centre) lies next to the torso marker LABELLED "Right" or "Left". Labels are
            invariant under a coordinate reflection, so this cue cannot be flipped by a mirrored export.
        E2b static hand chirality: in the right-hand construction (x = 5DistMC->2DistMC radial, y = wrist->3DistMC distal,
            z = x × y), a RIGHT hand has the thumb metacarpal cluster and the slightly flexed long fingers on +z (palmar);
            a LEFT hand on -z. Valid only if the lab frame is right-handed, which is checked by
        E2c body triple product: ((Right - Left) × (C7 - T12)) · (Sternum - C7) < 0 for a right-handed frame with correct torso
            labels (right × up = posterior).
  E3 inferred motion cues (lowest): signed palmar displacement during opposition / index flexion, measured in the MOVING palm
     frame of the same frame (never against the static trial).

EXPORT RELATION. FilteredTrajectories (the analysis input) are compared with OriginalTrajectories by an orthogonal fit with and
without swapping the torso labels Left<->Right: det = -1 with a 0.5 mm residual after the swap means the dataset authors
MIRRORED that recording (a left arm presented as a right arm, consistent with their right-arm OpenSim model) and relabelled the
torso markers. Such recordings already have right-hand chirality and must NOT be reflected again.

All functions take marker dictionaries {name: (N, 3) or (3,) array, metres}; NaN = missing (never filled).
"""
from __future__ import annotations
import numpy as np

VERSION = "bham-handside@1"
PALM = ("2DistMC", "3DistMC", "4DistMC", "5DistMC")
THUMB_MC = tuple(f"1MC{i}" for i in range(1, 7))
THUMB_DIST = ("1Dist1", "1Dist2", "1Dist3")
FINGER_MED = ("2Med", "3Med", "4Med", "5Med")
MIN_ABS_M = 0.008              # |cue| below 8 mm = not informative


def _get(M: dict, n: str):
    v = M.get(n)
    return None if v is None else np.asarray(v, float)


def _mean_of(M: dict, names) -> np.ndarray | None:
    arr = [np.asarray(M[n], float) for n in names if n in M]
    if not arr:
        return None
    with np.errstate(all="ignore"), _quiet():
        return np.nanmean(np.stack(arr), axis=0)


class _quiet:
    def __enter__(self):
        import warnings
        self._w = warnings.catch_warnings(); self._w.__enter__(); warnings.simplefilter("ignore", RuntimeWarning)

    def __exit__(self, *a):
        self._w.__exit__(*a)


def palm_axes_rh(M: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Right-hand construction from labels, per frame (or single frame): x radial, y distal, z = x × y."""
    wr = 0.5 * (_get(M, "Radius") + _get(M, "Ulna"))
    y = _get(M, "3DistMC") - wr
    y = y / np.linalg.norm(y, axis=-1, keepdims=True)
    x = _get(M, "2DistMC") - _get(M, "5DistMC")
    x = x - np.sum(x * y, axis=-1, keepdims=True) * y
    x = x / np.linalg.norm(x, axis=-1, keepdims=True)
    return x, y, np.cross(x, y)


def static_chirality(M: dict) -> dict:
    """E2b: palmar offsets (m) of the thumb-metacarpal cluster and of the long-finger middle-phalanx markers relative to the
    distal metacarpal markers, along z of the right-hand construction. Inputs may be (N,3) static frames (median used)."""
    _, _, z = palm_axes_rh(M)
    palm = _mean_of(M, PALM)
    out = {}
    for key, names in (("thumb_palmar_m", THUMB_MC), ("fingers_palmar_m", FINGER_MED)):
        c = _mean_of(M, names)
        if c is None:
            out[key] = None
            continue
        with _quiet():
            v = np.nanmedian(np.atleast_1d(np.sum((c - palm) * z, axis=-1)))
        out[key] = None if not np.isfinite(v) else float(v)
    cues = [v for v in out.values() if v is not None and abs(v) >= MIN_ABS_M]
    signs = {np.sign(v) for v in cues}
    out["chirality"] = None if len(signs) != 1 else ("right" if signs.pop() > 0 else "left")
    out["consistent"] = len({np.sign(v) for v in out.values() if isinstance(v, float) and v is not None}) <= 1
    return out


def torso_side(M: dict) -> dict:
    """E2a + E2c from static torso and elbow markers (labels only; reflection-invariant for E2a)."""
    with _quiet():
        g = {n: (np.nanmedian(np.atleast_2d(M[n]), axis=0) if n in M else np.full(3, np.nan))
             for n in ("Left", "Right", "Sternum", "C7", "T12", "LatElbow", "MedElbow")}
    el = 0.5 * (g["LatElbow"] + g["MedElbow"])
    dR, dL = float(np.linalg.norm(el - g["Right"])), float(np.linalg.norm(el - g["Left"]))
    side = None
    if np.isfinite(dR) and np.isfinite(dL) and abs(dR - dL) > 0.05:
        side = "right" if dR < dL else "left"
    tp = float(np.dot(np.cross(g["Right"] - g["Left"], g["C7"] - g["T12"]), g["Sternum"] - g["C7"]))
    return {"elbow_to_Right_m": dR if np.isfinite(dR) else None, "elbow_to_Left_m": dL if np.isfinite(dL) else None,
            "arm_side_by_label": side, "body_triple_product_m3": tp if np.isfinite(tp) else None,
            "lab_frame_right_handed": None if not np.isfinite(tp) else bool(tp < 0)}


def _palmar_offset(M: dict, segment) -> np.ndarray | None:
    _, _, z = palm_axes_rh(M)
    c, palm = _mean_of(M, segment), _mean_of(M, PALM)
    return None if c is None else np.atleast_1d(np.sum((c - palm) * z, axis=-1))


def motion_cue(M: dict, segment=THUMB_DIST) -> float | None:
    """E3: median palmar offset (m) of `segment` relative to the distal metacarpal markers over a movement task, each frame
    in its OWN palm frame (hand placement in the lab cancels). Index flexion keeps the fingertip palmar of the metacarpal
    plane and opposition keeps the distal thumb palmar; positive = palmar in the right-hand construction.
    (M7 first tried excursions relative to the static trial: rejected, because the static posture can be more flexed than the
    task's extension phases, e.g. B009.)"""
    v = _palmar_offset(M, segment)
    if v is None:
        return None
    v = v[np.isfinite(v)]
    return float(np.median(v)) if len(v) >= 10 else None


def static_frame_cue_m6(M_task: dict, M_static: dict, segment=THUMB_DIST) -> float | None:
    """The M6 cue, kept ONLY to document the defect: task positions minus the static template, projected on the STATIC
    palm normal. Depends on where the hand was placed in the lab, not on palmar motion."""
    _, _, z = palm_axes_rh({k: np.nanmean(np.atleast_2d(v), axis=0) for k, v in M_static.items()})
    c, c0 = _mean_of(M_task, segment), _mean_of({k: np.nanmean(np.atleast_2d(v), axis=0) for k, v in M_static.items()}, segment)
    if c is None or c0 is None:
        return None
    with _quiet():
        return float(np.nanmean((c - c0) @ z))


def _orth_fit(A: np.ndarray, B: np.ndarray, proper: bool):
    ca, cb = A.mean(0), B.mean(0)
    U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    if proper:
        d = np.sign(np.linalg.det(Vt.T @ U.T))
        R = Vt.T @ np.diag([1, 1, d]) @ U.T
    else:
        R = Vt.T @ U.T
    rms = float(np.sqrt(np.mean(np.sum(((A - ca) @ R.T + cb - B) ** 2, axis=1))))
    return R, rms


def export_relation(original: dict, filtered: dict) -> dict:
    """Best orthogonal map Original -> Filtered over all common, finite marker samples (frames must correspond), with and
    without the Left<->Right torso label swap. Returns the best hypothesis, its det and residual (m)."""
    hyps = {}
    for swap in (False, True):
        A, B = [], []
        for n, b in filtered.items():
            n2 = {"Left": "Right", "Right": "Left"}.get(n, n) if swap else n
            if n2 not in original:
                continue
            a, b = np.atleast_2d(original[n2]), np.atleast_2d(b)
            if a.shape != b.shape:
                continue
            ok = np.isfinite(a).all(1) & np.isfinite(b).all(1)
            A.append(a[ok]); B.append(b[ok])
        if not A or sum(len(x) for x in A) < 4:
            continue
        A, B = np.concatenate(A), np.concatenate(B)
        for proper in (True, False):
            R, rms = _orth_fit(A, B, proper)
            hyps[(swap, proper)] = {"swap_torso_labels": swap, "det": float(round(np.linalg.det(R))), "rms_m": rms}
    if not hyps:
        return {"relation": None}
    best = min(hyps.values(), key=lambda h: h["rms_m"])
    rel = "rotation" if best["det"] > 0 else "reflection"
    return {"relation": rel, **best, "source_mirrored": bool(best["det"] < 0),
            "hypotheses": sorted(hyps.values(), key=lambda h: h["rms_m"])}


def adjudicate(pid: str, dominant_hand: str | None, original_static: dict | None, filtered_static: dict | None,
               relation: dict | None, motion_original: dict | None = None) -> dict:
    """Combine the evidence into one row. Recorded side = E2 (both cues must agree, E2c must hold); E3 can only lower the
    confidence; dominance is compared, never used to decide."""
    row = {"participant": pid, "E1_explicit_record": None,
           "E1_note": "no per-recording hand-side field in the files inspected",
           "dominant_hand_demographics": dominant_hand}
    ts = torso_side(original_static) if original_static else {}
    sc = static_chirality(original_static) if original_static else {}
    row["E2a_torso_label_side"] = ts.get("arm_side_by_label")
    row["E2b_static_chirality_original"] = sc.get("chirality")
    row["E2b_detail"] = {k: sc.get(k) for k in ("thumb_palmar_m", "fingers_palmar_m")}
    row["E2c_lab_frame_right_handed"] = ts.get("lab_frame_right_handed")
    row["E2_detail"] = {k: ts.get(k) for k in ("elbow_to_Right_m", "elbow_to_Left_m", "body_triple_product_m3")}
    row["E3_motion_original"] = motion_original or {}
    e2 = [v for v in (row["E2a_torso_label_side"], row["E2b_static_chirality_original"]) if v]
    conflicts = []
    if len(set(e2)) > 1:
        conflicts.append("E2a and E2b disagree")
    if row["E2c_lab_frame_right_handed"] is False:
        conflicts.append("original lab frame not right-handed under the torso labels (E2b chirality unusable)")
    rec = e2[0] if e2 and not conflicts else None
    for k, v in (motion_original or {}).items():
        if rec and v is not None and abs(v) >= MIN_ABS_M and (v > 0) != (rec == "right"):
            conflicts.append(f"E3 {k} disagrees")
    row["recorded_side"] = rec
    row["conflicts"] = conflicts
    if rec is None:
        conf = "unresolved"
    elif len(set(e2)) == 1 and len(e2) == 2 and row["E2c_lab_frame_right_handed"] and not conflicts:
        conf = "high"
    elif not conflicts:
        conf = "medium"                                       # one E2 cue unavailable (e.g. a torso marker missing)
    else:
        conf = "low"
    row["confidence"] = conf
    row["matches_dominance"] = None if (rec is None or dominant_hand is None) else (rec == dominant_hand.lower())
    fs = static_chirality(filtered_static) if filtered_static else {}
    row["filtered_chirality"] = fs.get("chirality")
    row["export_relation"] = {k: v for k, v in (relation or {}).items() if k != "hypotheses"}
    # canonicalisation of the analysis input (Filtered): reflect only if the FILTERED data still have left-hand chirality
    row["reflect_filtered_to_canonical_right"] = None if fs.get("chirality") is None else (fs["chirality"] == "left")
    if rec == "left" and fs.get("chirality") == "right":
        row["canonicalisation_note"] = ("left hand mirrored by the dataset authors in the Filtered export (det -1, torso labels swapped); "
                                        "analysed without a further reflection")
    elif rec == "right" and fs.get("chirality") == "right":
        row["canonicalisation_note"] = "right hand; Filtered = proper rotation of Original; no reflection"
    else:
        row["canonicalisation_note"] = "see conflicts"
    return row
