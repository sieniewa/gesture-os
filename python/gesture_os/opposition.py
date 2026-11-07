"""Thumb-opposition / pinch evaluation and exploratory solver — revision 3 (M2b).
Mirrored (evaluation only) in web/src/core/opposition.ts. Exact definitions: docs/opposition-spec.md and
spec/opposition.json. Nothing here validates anatomy; "passes_provisional_checks" is NOT a validated natural pinch.

All geometry is evaluated on the canonical right-hand FK (palm frame, wrist off); every quantity is mirror-invariant.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
import numpy as np

from .kinematics import HandModel

CHAIN_LM = {"thumb": [1, 2, 3, 4], "index": [5, 6, 7, 8], "middle": [9, 10, 11, 12], "ring": [13, 14, 15, 16], "pinky": [17, 18, 19, 20]}
LONG = ["index", "middle", "ring", "pinky"]
DISTAL_JOINT = {"thumb": "thumb_ip_flex", "index": "index_dip_flex", "middle": "middle_dip_flex",
                "ring": "ring_dip_flex", "pinky": "pinky_dip_flex"}
FD_H = 1e-6
PINCH_TYPES = ("pulp", "tip", "lateral")


def load_params(path=None) -> dict:
    p = Path(path) if path else Path(__file__).resolve().parents[2] / "spec" / "opposition.json"
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


PARAMS = load_params()


def _angle(a, b) -> float:
    c = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    return math.acos(max(-1.0, min(1.0, c)))


def _unit(v):
    return v / np.linalg.norm(v)


# ----------------------------------------------------------------------------------------------- geometry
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
    s = np.where(~a_ok, 0.0, s)
    t = np.where(~a_ok & e_ok, np.clip(f / se, 0.0, 1.0), t)
    s = np.where(a_ok & ~e_ok, np.clip(-c / sa, 0.0, 1.0), s)
    t = np.where(~e_ok, 0.0, t)
    return np.linalg.norm((P1 + d1 * s[:, None]) - (P2 + d2 * t[:, None]), axis=1)


def contact_segment(finger: str, pinch_type: str) -> tuple[str, int]:
    return (finger, 1) if pinch_type == "lateral" else (finger, 2)


def capsule_pairs(target: str, pinch_type: str = "pulp", moving: tuple = ("thumb",)) -> list[tuple]:
    """(a1, b1, r1, a2, b2, r2, label) capsule pairs to check. `moving` = chains that move (thumb, target, ...)."""
    cap = PARAMS["capsules"]
    mov = set(moving) | {"thumb", target}
    segs = [(ch, k, lm[k], lm[k + 1], cap["radius_m"][ch][k]) for ch, lm in CHAIN_LM.items() for k in range(3)]
    segs += [("palm", -1, a, b, cap["radius_m"]["palm"]) for a, b in cap["palm_edges"]]
    contact = {("thumb", 2), contact_segment(target, pinch_type)}
    out = []
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            A, B = segs[i], segs[j]
            if not ({A[0], B[0]} & mov):
                continue
            if {A[2], A[3]} & {B[2], B[3]}:
                continue                                                     # adjacent
            pair = {(A[0], A[1]), (B[0], B[1])}
            palm = "palm" in (A[0], B[0])
            if palm and ("thumb", 0) in pair:
                continue                                                     # thenar attachment
            if palm and any(S[0] in LONG and S[1] == 0 for S in (A, B)):
                continue                                                     # knuckle-row artefact
            if pair == contact:
                continue                                                     # intended contact pair
            lab = lambda S: f"{S[0]}{S[1] + 1 if S[1] >= 0 else ''}"
            out.append((A[2], A[3], A[4], B[2], B[3], B[4], f"{lab(A)}-{lab(B)}"))
    return out


_PAIRS: dict = {}


def _pairs(target, pinch_type, moving):
    key = (target, pinch_type, tuple(sorted(set(moving))))
    if key not in _PAIRS:
        pr = capsule_pairs(target, pinch_type, moving)
        _PAIRS[key] = (np.array([[p[0], p[1], p[3], p[4]] for p in pr]), np.array([p[2] + p[5] for p in pr]), [p[6] for p in pr])
    return _PAIRS[key]


# --------------------------------------------------------------------------------------- bounds and joints
def solver_bounds(model: HandModel, mode: str = "visualization", thumb_lower_deg: float | None = None) -> dict:
    """Bounds used by the solver and the limit diagnostic. mode: 'visualization' (legacy M1 slider ranges) or
    'exploration' (M2b exploratory thumb MCP/IP ranges). thumb_lower_deg overrides BOTH thumb MCP and IP lower bounds
    (sensitivity study). Never anatomical ROM."""
    b = {k: tuple(v) for k, v in model.spec.visualization_bounds.items()}
    if mode == "exploration":
        for j, v in PARAMS["solver_bounds"]["exploration_overrides_rad"].items():
            b[j] = tuple(v)
    elif mode != "visualization":
        raise ValueError(mode)
    if thumb_lower_deg is not None:
        for j in ("thumb_mcp_flex", "thumb_ip_flex"):
            b[j] = (math.radians(thumb_lower_deg), b[j][1])
    return b


def pinch_joints(model: HandModel, finger: str) -> list[str]:
    thumb = [j["name"] for j in model.spec.raw["joints"] if j["group"] == "thumb"]
    return thumb + [f"{finger}_mcp_flex", f"{finger}_mcp_abd", f"{finger}_pip_flex", f"{finger}_dip_flex"]


def moving_joints(model: HandModel, finger: str, relax: str = "R0") -> list[str]:
    js = pinch_joints(model, finger)
    if relax == "R2":
        js += [f"{o}_{j}" for o in LONG if o != finger for j in ("mcp_flex", "pip_flex", "dip_flex")]
    return js


def moving_chains(finger: str, relax: str = "R0") -> tuple:
    return ("thumb", finger) if relax == "R0" else ("thumb", *LONG)


def base_pose(model: HandModel, finger: str, relax: str = "R0") -> dict:
    q = model.preset("neutral")
    if relax in ("R1", "R2"):
        post = PARAMS["relaxation"]["R1"]["posture_rad"]
        for o in LONG:
            if o != finger:
                for j, v in post.items():
                    q[f"{o}_{j}"] = v
    return q


# ------------------------------------------------------------------------------------------- evaluation
def _fk(model, q):
    return model.forward(q, "right").landmarks


def _contact(model, q, L, chain, pinch_type, as_thumb):
    """Contact point, contact normal, radius and local pad frame for one side of the pinch."""
    lm = CHAIN_LM[chain]
    pad = PARAMS["pad"]
    if not as_thumb and pinch_type == "lateral":
        A, B = L[lm[1]], L[lm[2]]                                            # middle phalanx PIP->DIP
        c = 0.5 * (A + B)
        t = _unit(B - A)
        j = f"{chain}_pip_flex"
        n = _unit(_fk(model, {**q, j: q[j] + FD_H})[lm[2]] - _fk(model, {**q, j: q[j] - FD_H})[lm[2]])
        b = np.cross(t, n)
        return c, _unit(b), PARAMS["capsules"]["radius_m"][chain][1], {"n": n, "t": t, "b": b}
    J, T = L[lm[2]], L[lm[3]]
    t = _unit(T - J)
    j = DISTAL_JOINT[chain]
    n = _unit(_fk(model, {**q, j: q[j] + FD_H})[lm[3]] - _fk(model, {**q, j: q[j] - FD_H})[lm[3]])
    frame = {"n": n, "t": t, "b": np.cross(t, n)}
    r = pad["radius_m"][chain]
    if pinch_type == "tip":
        return T, t, r * pad["tip_radius_scale"], frame
    return J + pad["fraction_along_distal_segment"] * (T - J), n, r, frame


def sideways_tilt(model: HandModel, L, finger: str) -> float:
    """Signed (radial +) angle of the proximal phalanx out of the finger's neutral sagittal plane."""
    lm = CHAIN_LM[finger]
    u = _unit(L[lm[1]] - L[lm[0]])
    x_rest = model._bases[finger][:, 0]
    return math.asin(max(-1.0, min(1.0, float(np.dot(u, x_rest)))))


def evaluate_pinch(model: HandModel, q: dict, finger: str, handedness: str = "right", pinch_type: str = "pulp",
                   bounds: dict | None = None, relax: str = "R0", sensitivity: bool = True, checks: dict | None = None) -> dict:
    """Complete pinch evaluation (no missing joints allowed). handedness is accepted for API symmetry; all reported
    quantities are mirror-invariant and computed on the canonical right hand."""
    if pinch_type not in PINCH_TYPES:
        raise ValueError(pinch_type)
    if pinch_type == "lateral" and finger != "index":
        raise ValueError("lateral pinch is defined for the index finger only")
    ck = checks or PARAMS["checks"]
    res = model.forward(q, "right")
    if not res.valid.all():
        raise ValueError("pinch evaluation requires a complete pose (no missing joints)")
    L = res.landmarks
    ct, nt, rt, ft = _contact(model, q, L, "thumb", pinch_type, True)
    cf, nf, rf, ff = _contact(model, q, L, finger, pinch_type, False)
    sep = float(np.linalg.norm(cf - ct) - (rt + rf))
    mismatch = _angle(nt, -nf)
    facing = max(_angle(nt, cf - ct), _angle(nf, ct - cf))
    flex = {k: float(q[f"{finger}_{k}_flex"]) for k in ("mcp", "pip", "dip")}
    curl = sum(max(0.0, v) for v in flex.values())
    tilt = sideways_tilt(model, L, finger)
    hook = flex["dip"] - flex["pip"]
    thumb_z = float(min(L[3][2], L[4][2]))
    idx, rsum, labels = _pairs(finger, pinch_type, moving_chains(finger, relax))
    pen = rsum - segment_distances(L[idx[:, 0]], L[idx[:, 1]], L[idx[:, 2]], L[idx[:, 3]])
    k = int(np.argmax(pen))
    max_pen = float(max(0.0, pen[k]))
    bnd = bounds or {kk: tuple(v) for kk, v in model.spec.visualization_bounds.items()}
    limits = []
    for j in moving_joints(model, finger, relax):
        lo, hi = bnd[j]
        dl, dh = q[j] - lo, hi - q[j]
        limits.append({"joint": j, "value_rad": float(q[j]), "lower_rad": lo, "upper_rad": hi,
                       "margin_rad": float(min(dl, dh)), "margin_fraction": float(min(dl, dh) / (hi - lo)),
                       "nearer_bound": "lower" if dl <= dh else "upper"})
    lim = min(limits, key=lambda x: x["margin_fraction"])
    hyper_thr = PARAMS["solver_bounds"]["hyperextension_report_threshold_rad"]
    out = {
        "finger": finger, "pinch_type": pinch_type, "relaxation": relax,
        "tip_separation_m": float(np.linalg.norm(L[4] - L[CHAIN_LM[finger][3]])),
        "surface_separation_m": sep, "pad_gap_m": sep,
        "normal_mismatch_rad": mismatch, "pad_opposition_angle_rad": mismatch, "pad_facing_angle_rad": facing,
        "pad_frames": {"thumb": {k2: v.tolist() for k2, v in ft.items()}, finger: {k2: v.tolist() for k2, v in ff.items()}},
        "target_flexion_rad": flex, "curl_rad": float(curl), "finger_total_flexion_rad": float(sum(flex.values())),
        "dip_minus_pip_rad": float(hook), "sideways_tilt_rad": float(tilt),
        "finger_abduction_abs_rad": float(abs(q[f"{finger}_mcp_abd"])), "thumb_min_palmar_z_m": thumb_z,
        "max_penetration_m": max_pen, "max_penetration_pair": labels[k] if max_pen > 0 else None,
        "penetrating_pairs": [{"pair": labels[i], "depth_m": float(pen[i])} for i in np.nonzero(pen > ck["self_intersection"]["penetration_max_m"])[0]],
        "joint_limits": limits, "limit_contacts": [x for x in limits if x["margin_fraction"] < ck["limit_margin"]["min_fraction"]],
        "min_limit_margin_fraction": lim["margin_fraction"], "limiting_joint": lim["joint"],
        "thumb_hyperextension": {j: float(q[j]) for j in ("thumb_mcp_flex", "thumb_ip_flex") if q[j] < hyper_thr},
    }
    if sensitivity:
        js = pinch_joints(model, finger)
        tot = 0.0
        for j in js:
            P = _fk(model, {**q, j: q[j] + FD_H}); M = _fk(model, {**q, j: q[j] - FD_H})
            relp = _contact(model, {**q, j: q[j] + FD_H}, P, finger, pinch_type, False)[0] - _contact(model, {**q, j: q[j] + FD_H}, P, "thumb", pinch_type, True)[0]
            relm = _contact(model, {**q, j: q[j] - FD_H}, M, finger, pinch_type, False)[0] - _contact(model, {**q, j: q[j] - FD_H}, M, "thumb", pinch_type, True)[0]
            g = np.linalg.norm(relp - relm) / (2 * FD_H)
            tot += (g * 1000.0 * math.pi / 180.0) ** 2
        out["contact_sensitivity_mm_per_deg"] = math.sqrt(tot / len(js))
    out["checks"] = {
        "surface_contact": abs(sep - ck["surface_contact"].get("target_m", 0.0)) <= ck["surface_contact"]["abs_max_m"],
        "normals_opposed": mismatch <= ck["normal_mismatch"]["max_rad"],
        "contacts_facing": facing <= ck["facing"]["max_rad"],
        "no_hook": hook <= ck["no_hook"]["dip_minus_pip_max_rad"],
        "curl_within_limit": curl <= ck["curl"]["max_rad"],
        "sideways_tilt_within_limit": abs(tilt) <= ck["sideways_tilt"]["abs_max_rad"],
        "no_self_intersection": max_pen <= ck["self_intersection"]["penetration_max_m"],
        "within_limit_margin": lim["margin_fraction"] >= ck["limit_margin"]["min_fraction"],
        "thumb_palmar": thumb_z >= ck["thumb_palmar"]["min_z_m"],
    }
    out["checks"] = {k2: bool(v) for k2, v in out["checks"].items()}
    out["passes_provisional_checks"] = all(out["checks"].values())
    return out


# --------------------------------------------------------------------------------------------- objective
def objective(model: HandModel, q: dict, finger: str, pinch_type: str = "pulp", bounds: dict | None = None,
              relax: str = "R0", checks: dict | None = None, gap_target_m: float = 0.0) -> float:
    o = PARAMS["objective"]
    ck = checks or PARAMS["checks"]
    m = evaluate_pinch(model, q, finger, pinch_type=pinch_type, bounds=bounds, relax=relax, sensitivity=False, checks=ck)
    hinge = lambda x: max(0.0, x)
    J = ((m["surface_separation_m"] - gap_target_m) / o["gap_scale_m"]) ** 2
    J += (hinge(m["normal_mismatch_rad"] - (ck["normal_mismatch"].get("target_rad", 0.0))) / o["angle_scale_rad"]) ** 2
    J += (hinge(m["pad_facing_angle_rad"] - (ck["facing"].get("target_rad", 0.0))) / o["angle_scale_rad"]) ** 2
    J += (hinge(m["dip_minus_pip_rad"] - ck["no_hook"]["dip_minus_pip_max_rad"]) / o["hook_scale_rad"]) ** 2
    J += (hinge(m["curl_rad"] - ck["curl"]["max_rad"]) / o["hook_scale_rad"]) ** 2
    J += (hinge(abs(m["sideways_tilt_rad"]) - ck["sideways_tilt"]["abs_max_rad"]) / o["tilt_scale_rad"]) ** 2
    J += (hinge(m["max_penetration_m"] - ck["self_intersection"]["penetration_max_m"]) / o["penetration_scale_m"]) ** 2
    J += (hinge(ck["limit_margin"]["min_fraction"] - m["min_limit_margin_fraction"]) / o["limit_scale_fraction"]) ** 2
    J += (hinge(ck["thumb_palmar"]["min_z_m"] - m["thumb_min_palmar_z_m"]) / o["palmar_scale_m"]) ** 2
    bnd = bounds or model.spec.visualization_bounds
    J += o["regulariser_weight"] * sum(((q[j] - 0.5 * (bnd[j][0] + bnd[j][1])) / (0.5 * (bnd[j][1] - bnd[j][0]))) ** 2
                                       for j in pinch_joints(model, finger))
    if relax == "R2":
        post = PARAMS["relaxation"]["R1"]["posture_rad"]
        for oth in LONG:
            if oth == finger:
                continue
            for jj in ("mcp_flex", "pip_flex", "dip_flex"):
                j = f"{oth}_{jj}"
                J += o["r2_smoothness_weight"] * ((q[j] - post[jj]) / (bnd[j][1] - bnd[j][0])) ** 2
            J += (hinge(q[f"{oth}_dip_flex"] - q[f"{oth}_pip_flex"] - ck["no_hook"]["dip_minus_pip_max_rad"]) / o["hook_scale_rad"]) ** 2
    return J


# ------------------------------------------------------------------------------------------------ solver
def coordinate_descent(cost, lows, highs, n_samples=250, seed=0, tol=1e-4, max_evals=6000, init=None) -> dict:
    """The optimizer engine used by every M2b solve (and by tools/solver_benchmark.py).
    Best of n_samples seeded uniform samples within [lows, highs] (or `init`), then coordinate descent with step
    halving 0.1 -> tol, capped at max_evals. Termination: 'step_tolerance' | 'max_evaluations'."""
    rng = np.random.default_rng(seed)
    lows, highs = np.asarray(lows, float), np.asarray(highs, float)
    evals = 0

    def f(v):
        nonlocal evals
        evals += 1
        return cost(v)

    if init is not None:
        v = np.clip(np.asarray(init, float), lows, highs); c = f(v)
    else:
        c, v = math.inf, None
        for _ in range(n_samples):
            s_ = rng.uniform(lows, highs)
            cs = f(s_)
            if cs < c:
                c, v = cs, s_
    step, term = 0.1, "step_tolerance"
    while step > tol:
        if evals >= max_evals:
            term = "max_evaluations"
            break
        improved = False
        for k in range(len(v)):
            for sgn in (-1, 1):
                w = v.copy()
                w[k] = min(max(w[k] + sgn * step, lows[k]), highs[k])
                cw = f(w)
                if cw < c:
                    v, c, improved = w, cw, True
        if not improved:
            step /= 2
    return {"x": v, "cost": float(c), "evaluations": evals, "termination": term, "seed": seed,
            "n_samples": n_samples, "max_evals": max_evals, "tol": tol}


def solve_pinch(model: HandModel, finger: str, pinch_type: str = "pulp", relax: str = "R0", bounds: dict | None = None,
                n_samples: int = 250, seed: int = 0, tol: float = 1e-4, max_evals: int = 6000, checks: dict | None = None,
                gap_target_m: float = 0.0, init=None) -> dict:
    """ONE independent start of the exploratory pinch solver (see coordinate_descent)."""
    bnd = bounds or {k: tuple(v) for k, v in model.spec.visualization_bounds.items()}
    js = moving_joints(model, finger, relax)
    base = base_pose(model, finger, relax)
    cost = lambda v: objective(model, {**base, **dict(zip(js, v))}, finger, pinch_type, bnd, relax, checks, gap_target_m)
    r = coordinate_descent(cost, [bnd[j][0] for j in js], [bnd[j][1] for j in js], n_samples, seed, tol, max_evals, init)
    q = {**base, **{j: float(x) for j, x in zip(js, r.pop("x"))}}
    return {"q": q, **r}
