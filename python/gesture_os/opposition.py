"""Thumb-opposition / pinch quality evaluation (M2 study tool). Mirrored in web/src/core/opposition.ts.

Contact is evaluated at the finger PADS, not by coincidence of the tip landmarks:
  pad center  c = J + f * (tip - J), J = most distal joint landmark (thumb IP / finger DIP), f = pad fraction
  pad normal  n = unit d(tip)/d(q_distal_joint)  (direction the tip moves under positive flexion = pad side)
  pad gap       = |c_t - c_f| - (r_t + r_f)        (0 = pad surfaces touch; < 0 = overlap)
  opposition    = angle(n_t, -n_f)                  (0 = pads face each other)
  facing        = max(angle(n_t, c_f - c_t), angle(n_f, c_t - c_f))
Plus finger curl (total flexion, DIP-PIP "hook"), capsule self-intersection, visualization-bound margin and
contact sensitivity. All parameters come from spec/opposition.json and are ILLUSTRATIVE; the rubric is a
PROVISIONAL proposal, not an acceptance criterion and not evidence of anatomical validity.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
import numpy as np

from .kinematics import HandModel

CHAIN_LM = {"thumb": [1, 2, 3, 4], "index": [5, 6, 7, 8], "middle": [9, 10, 11, 12], "ring": [13, 14, 15, 16], "pinky": [17, 18, 19, 20]}
DISTAL_JOINT = {"thumb": "thumb_ip_flex", "index": "index_dip_flex", "middle": "middle_dip_flex",
                "ring": "ring_dip_flex", "pinky": "pinky_dip_flex"}
FD_H = 1e-6


def load_params(path=None) -> dict:
    p = Path(path) if path else Path(__file__).resolve().parents[2] / "spec" / "opposition.json"
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


PARAMS = load_params()


def _angle(a, b) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    c = float(np.dot(a, b) / (na * nb))
    return math.acos(max(-1.0, min(1.0, c)))


def segment_distances(P1, Q1, P2, Q2) -> np.ndarray:
    """Vectorised minimum distance between segment pairs [P1,Q1] and [P2,Q2] (arrays N x 3). Ericson, RTCD 5.1.9."""
    d1, d2, r = Q1 - P1, Q2 - P2, P1 - P2
    a = np.einsum("ij,ij->i", d1, d1)
    e = np.einsum("ij,ij->i", d2, d2)
    f = np.einsum("ij,ij->i", d2, r)
    c = np.einsum("ij,ij->i", d1, r)
    b = np.einsum("ij,ij->i", d1, d2)
    EPS = 1e-18
    a_ok, e_ok = a > EPS, e > EPS
    sa, se = np.where(a_ok, a, 1.0), np.where(e_ok, e, 1.0)
    denom = a * e - b * b
    s = np.where(denom > EPS, np.clip((b * f - c * e) / np.where(denom > EPS, denom, 1.0), 0.0, 1.0), 0.0)
    t = (b * s + f) / se
    s = np.where(t < 0, np.clip(-c / sa, 0.0, 1.0), np.where(t > 1, np.clip((b - c) / sa, 0.0, 1.0), s))
    t = np.clip(t, 0.0, 1.0)
    # degenerate segments (Ericson 5.1.9): first is a point -> s = 0; second is a point -> t = 0
    s = np.where(~a_ok, 0.0, s)
    t = np.where(~a_ok & e_ok, np.clip(f / se, 0.0, 1.0), t)
    s = np.where(a_ok & ~e_ok, np.clip(-c / sa, 0.0, 1.0), s)
    t = np.where(~e_ok, 0.0, t)
    C1 = P1 + d1 * s[:, None]
    C2 = P2 + d2 * t[:, None]
    return np.linalg.norm(C1 - C2, axis=1)


def capsule_pairs(target: str, params=PARAMS) -> list[tuple]:
    """List of (a1, b1, r1, a2, b2, r2, label) capsule pairs to check for a pinch with `target`."""
    cap = params["capsules"]
    segs = []
    for ch, lm in CHAIN_LM.items():
        for k in range(3):
            segs.append((ch, k, lm[k], lm[k + 1], cap["radius_m"][ch][k]))
    for a, b in cap["palm_edges"]:
        segs.append(("palm", -1, a, b, cap["radius_m"]["palm"]))
    out = []
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            A, B = segs[i], segs[j]
            if not ({A[0], B[0]} & {"thumb", target}):
                continue
            if len({A[2], A[3]} & {B[2], B[3]}):
                continue                                     # adjacent (shared landmark)
            pair = {(A[0], A[1]), (B[0], B[1])}
            if ("thumb", 0) in pair and (A[0] == "palm" or B[0] == "palm"):
                continue                                     # thumb metacarpal vs palm (thenar attachment)
            if any(A_[0] not in ("palm", "thumb") and A_[1] == 0 for A_ in (A, B)) and "palm" in (A[0], B[0]):
                continue                                     # finger proximal phalanx vs palm (knuckle-row artefact)
            if pair == {("thumb", 2), (target, 2)}:
                continue                                     # intended contact pair
            out.append((A[2], A[3], A[4], B[2], B[3], B[4], f"{A[0]}{A[1] + 1 if A[1] >= 0 else ''}-{B[0]}{B[1] + 1 if B[1] >= 0 else ''}"))
    return out


_PAIR_CACHE: dict = {}


def _pairs(target):
    if target not in _PAIR_CACHE:
        pr = capsule_pairs(target)
        _PAIR_CACHE[target] = (np.array([[p[0], p[1], p[3], p[4]] for p in pr]), np.array([p[2] + p[5] for p in pr]), [p[6] for p in pr])
    return _PAIR_CACHE[target]


def pinch_joints(model: HandModel, finger: str) -> list[str]:
    thumb = [j["name"] for j in model.spec.raw["joints"] if j["group"] == "thumb"]
    return thumb + [f"{finger}_mcp_flex", f"{finger}_mcp_abd", f"{finger}_pip_flex", f"{finger}_dip_flex"]


def _pad(model, q, chain, hand, L):
    lm = CHAIN_LM[chain]
    f = PARAMS["pad"]["fraction_along_distal_segment"]
    c = L[lm[2]] + f * (L[lm[3]] - L[lm[2]])
    j = DISTAL_JOINT[chain]
    Lp = model.forward({**q, j: q[j] + FD_H}, hand).landmarks[lm[3]]
    Lm = model.forward({**q, j: q[j] - FD_H}, hand).landmarks[lm[3]]
    n = (Lp - Lm) / (2 * FD_H)
    return c, n / np.linalg.norm(n), PARAMS["pad"]["radius_m"][chain]


def evaluate_pinch(model: HandModel, q: dict, finger: str, handedness: str = "right", sensitivity: bool = True) -> dict:
    """Pinch quality between thumb and `finger` for complete joint values q (no missing joints allowed)."""
    rub = PARAMS["rubric"]
    res = model.forward(q, handedness)
    if not res.valid.all():
        raise ValueError("pinch evaluation requires a complete pose (no missing joints)")
    L = res.landmarks
    ct, nt, rt = _pad(model, q, "thumb", handedness, L)
    cf, nf, rf = _pad(model, q, finger, handedness, L)
    gap = float(np.linalg.norm(cf - ct) - (rt + rf))
    opp = _angle(nt, -nf)
    facing = max(_angle(nt, cf - ct), _angle(nf, ct - cf))
    total = q[f"{finger}_mcp_flex"] + q[f"{finger}_pip_flex"] + q[f"{finger}_dip_flex"]
    abd = abs(q[f"{finger}_mcp_abd"])
    thumb_z = float(min(L[3][2], L[4][2]))   # palm-frame Z (palmar +); reflection only flips X, wrist off
    hook = q[f"{finger}_dip_flex"] - q[f"{finger}_pip_flex"]
    idx, rsum, labels = _pairs(finger)
    d = segment_distances(L[idx[:, 0]], L[idx[:, 1]], L[idx[:, 2]], L[idx[:, 3]])
    pen = rsum - d
    k = int(np.argmax(pen))
    max_pen = float(max(0.0, pen[k]))
    vb = model.spec.visualization_bounds
    margins = {j: min(q[j] - vb[j][0], vb[j][1] - q[j]) / (vb[j][1] - vb[j][0]) for j in pinch_joints(model, finger)}
    lim_j = min(margins, key=margins.get)
    out = {
        "finger": finger, "tip_separation_m": float(np.linalg.norm(L[4] - L[CHAIN_LM[finger][3]])),
        "pad_gap_m": gap, "pad_opposition_angle_rad": opp, "pad_facing_angle_rad": facing,
        "finger_total_flexion_rad": float(total), "dip_minus_pip_rad": float(hook),
        "finger_abduction_abs_rad": float(abd), "thumb_min_palmar_z_m": thumb_z,
        "max_penetration_m": max_pen, "max_penetration_pair": labels[k] if max_pen > 0 else None,
        "penetrating_pairs": [labels[i] for i in np.nonzero(pen > rub["penetration_max_m"])[0]],
        "min_limit_margin_fraction": float(margins[lim_j]), "limiting_joint": lim_j,
    }
    if sensitivity:
        js = pinch_joints(model, finger)
        tot = 0.0
        for j in js:
            Lp = model.forward({**q, j: q[j] + FD_H}, handedness).landmarks
            Lm = model.forward({**q, j: q[j] - FD_H}, handedness).landmarks
            f = PARAMS["pad"]["fraction_along_distal_segment"]
            rel = lambda L_: (L_[CHAIN_LM[finger][2]] + f * (L_[CHAIN_LM[finger][3]] - L_[CHAIN_LM[finger][2]])) - (L_[3] + f * (L_[4] - L_[3]))
            g = np.linalg.norm(rel(Lp) - rel(Lm)) / (2 * FD_H)        # m per rad
            tot += (g * 1000.0 * math.pi / 180.0) ** 2                 # mm per degree
        out["contact_sensitivity_mm_per_deg"] = math.sqrt(tot / len(js))
    out["rubric"] = {
        "pad_contact": abs(gap) <= rub["pad_gap_abs_max_m"],
        "pads_opposed": opp <= rub["pad_opposition_angle_max_rad"],
        "pads_facing": facing <= rub["pad_facing_angle_max_rad"],
        "no_hook": hook <= rub["dip_minus_pip_max_rad"] and total <= rub["finger_total_flexion_max_rad"],
        "no_self_intersection": max_pen <= rub["penetration_max_m"],
        "within_limit_margin": margins[lim_j] >= rub["limit_margin_min_fraction"],
        "moderate_finger_abduction": abd <= rub["finger_abduction_abs_max_rad"],
        "thumb_palmar": thumb_z >= rub["thumb_palmar_min_z_m"],
    }
    out["rubric"] = {k: bool(v) for k, v in out["rubric"].items()}
    out["natural_provisional"] = all(out["rubric"].values())
    return out


def objective(model: HandModel, q: dict, finger: str) -> float:
    o, rub = PARAMS["objective"], PARAMS["rubric"]
    m = evaluate_pinch(model, q, finger, sensitivity=False)
    J = (m["pad_gap_m"] / o["gap_scale_m"]) ** 2
    J += (m["pad_opposition_angle_rad"] / o["angle_scale_rad"]) ** 2
    J += (m["pad_facing_angle_rad"] / o["angle_scale_rad"]) ** 2
    J += (max(0.0, m["dip_minus_pip_rad"] - rub["dip_minus_pip_max_rad"]) / o["hook_scale_rad"]) ** 2
    J += (max(0.0, m["finger_total_flexion_rad"] - rub["finger_total_flexion_max_rad"]) / o["hook_scale_rad"]) ** 2
    J += (max(0.0, m["max_penetration_m"] - rub["penetration_max_m"]) / o["penetration_scale_m"]) ** 2
    J += (max(0.0, rub["limit_margin_min_fraction"] - m["min_limit_margin_fraction"]) / o["limit_scale_fraction"]) ** 2
    J += (max(0.0, m["finger_abduction_abs_rad"] - rub["finger_abduction_abs_max_rad"]) / o["abduction_scale_rad"]) ** 2
    J += (max(0.0, rub["thumb_palmar_min_z_m"] - m["thumb_min_palmar_z_m"]) / o["palmar_scale_m"]) ** 2
    vb = model.spec.visualization_bounds
    J += o["regulariser_weight"] * sum(((q[j] - 0.5 * (vb[j][0] + vb[j][1])) / (0.5 * (vb[j][1] - vb[j][0]))) ** 2
                                       for j in pinch_joints(model, finger))
    return J


def solve_pinch(model: HandModel, finger: str, n_samples=400, n_starts=3, seed=0, tol=1e-4) -> tuple[dict, float]:
    """Random sampling + coordinate descent within visualization bounds. Non-target fingers neutral, wrist off."""
    vb = model.spec.visualization_bounds
    js = pinch_joints(model, finger)
    base = model.preset("neutral")
    rng = np.random.default_rng(seed)
    cost = lambda v: objective(model, {**base, **dict(zip(js, v))}, finger)
    samples = [np.array([rng.uniform(*vb[j]) for j in js]) for _ in range(n_samples)]
    scored = sorted(((cost(v), i) for i, v in enumerate(samples)))[:n_starts]
    best = (math.inf, None)
    for c0, i in scored:
        v, c, step = samples[i].copy(), c0, 0.1
        while step > tol:
            improved = False
            for k in range(len(js)):
                for sgn in (-1, 1):
                    w = v.copy()
                    w[k] = min(max(w[k] + sgn * step, vb[js[k]][0]), vb[js[k]][1])
                    cw = cost(w)
                    if cw < c:
                        v, c, improved = w, cw, True
            if not improved:
                step /= 2
        if c < best[0]:
            best = (c, v)
    return {**base, **{j: float(v) for j, v in zip(js, best[1])}}, float(best[0])
