"""Opposition evaluation on the unified capsule + contact-patch geometry (geometry "contact-v1", opposition revision 5, M4).

This is the ACTIVE geometric reference for opposition pass/fail. The pad/tip-sphere evaluation of revisions 1-4 is kept
verbatim as the versioned legacy geometry "sphere-v0" (`opposition.evaluate_pinch(..., geometry="sphere-v0")`) so that
historical results stay reproducible; it is never used for new pass/fail.

One geometry for everything: bones are the capsules of spec/opposition.json (capsules.radius_m); contact locations are
the patches of spec/contact_surfaces.json; the solver, the evaluation, and the Hand Lab rendering all use these. Contact is
INFERRED from a rigid-capsule model (no soft tissue); it is never a measurement of a deformable finger pad.

Quantities (all exact unless labelled approximate):
  whole_capsule_gap_m    min over ALL thumb x target bone pairs of (axis distance - r1 - r2)
  permitted_bone_gap_m   the same for the SELECTED permitted bone pair (the permitted pair with the smallest gap)
  patch_gap_m            = permitted_bone_gap_m when both contact points lie on their patches (exact; patch_gap_exact=True),
                           otherwise None (the patch-to-patch distance is then not computed exactly)
  patch_gap_sampled_m    APPROXIMATE unsigned distance between sampled patch points (upper bound on the true unsigned
                           patch-to-patch distance; resolution set by contact_surfaces.json "sampling"); diagnostic only
  patch_alignment_rad    max(angle(d, centre normal of the thumb patch), angle(-d, centre normal of the target patch)),
                           d = unit contact direction thumb -> target at the exact capsule contact (research placeholder
                           thresholds 30/45/40 deg, see spec/opposition.json checks_contact_v1)
Pass/fail uses exact quantities only.
"""
from __future__ import annotations
import copy
import math
import numpy as np

from .kinematics import HandModel
from . import opposition as opp
from . import contact as con

GEOMETRY = "contact-v1"
SAFETY_MARGIN = 1e-8          # solver constraints are g >= 1e-8 (m or rad) so float noise cannot flip a boundary result


class DegenerateGeometry(ValueError):
    """A bone of zero length or a non-finite landmark: contact geometry is undefined."""


def effective_checks_v1(pinch_type: str, checks: dict | None = None) -> dict:
    """Checks for contact-v1: base checks of spec/opposition.json (no_hook, curl, tilt, self_intersection, limit margin,
    thumb_palmar) + checks_contact_v1 (surface_contact, patch_alignment for this pinch type). `checks` overrides (deep merge)."""
    P = opp.PARAMS
    ck = {k: copy.deepcopy(v) for k, v in P["checks"].items() if k not in ("normal_mismatch", "facing")}
    c1 = P["checks_contact_v1"]
    ck["surface_contact"] = copy.deepcopy(c1["surface_contact"])
    ck["patch_alignment"] = {"max_rad": c1["patch_alignment"]["max_rad_by_pinch_type"][pinch_type],
                             "definition": c1["patch_alignment"]["definition"]}
    for k, v in (checks or {}).items():
        if k in ("normal_mismatch", "facing"):
            continue                                                  # sphere-v0 only; not meaningful for capsules
        ck[k] = {**ck.get(k, {}), **v}
    return ck


def _frames(model: HandModel, q: dict, L: np.ndarray, finger: str) -> dict:
    if not np.all(np.isfinite(L)):
        raise DegenerateGeometry("non-finite landmarks")
    fr = {}
    for ch in ("thumb", finger):
        for k in range(3):
            lm = opp.CHAIN_LM[ch]
            if np.linalg.norm(L[lm[k + 1]] - L[lm[k]]) < 1e-9:
                raise DegenerateGeometry(f"zero-length bone {ch}{k + 1}")
            f = con.bone_frame(model, q, L, ch, k)
            if not (np.all(np.isfinite(f.n)) and np.all(np.isfinite(f.t))):
                raise DegenerateGeometry(f"undefined frame for {ch}{k + 1}")
            fr[(ch, k)] = f
    return fr


def contact_geometry(frames: dict, finger: str, pinch_type: str, pair_index: int | None = None) -> dict:
    """Pure geometry from bone frames: exact capsule contacts, patch membership and smooth constraint terms."""
    spec = con.CFG["pinch_types"][pinch_type]
    allc = {(k1, k2): con.capsule_contact(frames[("thumb", k1)], frames[(finger, k2)]) for k1 in range(3) for k2 in range(3)}
    pairs = []
    for i, (pa, pb) in enumerate(spec["permitted_pairs"]):
        S1, S2 = con.ContactSurface.from_config(pa, finger), con.ContactSurface.from_config(pb, finger)
        f1, f2 = frames[(S1.chain, S1.link)], frames[(S2.chain, S2.link)]
        c = allc[(S1.link, S2.link)]
        l1, l2 = S1.local(f1, c["s1"], c["dir"]), S2.local(f2, c["s2"], -c["dir"])
        a1, a2 = con._angle(c["dir"], S1.center_normal(f1)), con._angle(-c["dir"], S2.center_normal(f2))
        pairs.append({"index": i, "thumb_patch": pa, "target_patch": pb, "bones": (S1.link, S2.link), "S": (S1, S2),
                      "f": (f1, f2), "c": c, "local": (l1, l2), "in_patch": (S1.contains(l1), S2.contains(l2)),
                      "alignment": (a1, a2)})
    sel = pairs[pair_index] if pair_index is not None else min(pairs, key=lambda p: p["c"]["gap_m"])
    others = [c["gap_m"] for kk, c in allc.items() if kk != sel["bones"]]
    return {"all": allc, "pairs": pairs, "sel": sel, "whole_gap": min(c["gap_m"] for c in allc.values()),
            "other_min_gap": min(others) if others else math.inf}


def patch_constraints(S: con.ContactSurface, loc: dict) -> list[tuple[float, float]]:
    """(g, scale) pairs, g >= 0 meaning 'the contact point lies on patch S'. Axial terms are fractions (scale 0.1),
    angular terms radians (scale 10 deg)."""
    p, D10 = S.params, math.radians(10)
    if S.kind == "side":
        return [(loc["s"] - p["s_min"], 0.1), (p["s_max"] - loc["s"], 0.1),
                (p["phi_half_width"] - abs(con._wrap(loc["phi_rad"] - p["phi_center"])), D10),
                (loc["angle_from_axis_rad"] - math.pi / 2 + 1e-9, D10)]          # not on the distal cap
    return [(p["cone_half_angle"] - loc["angle_from_axis_rad"], D10)]          # on the distal cap, within the cone


def evaluate_pinch_v1(model: HandModel, q: dict, finger: str, pinch_type: str = "pulp", bounds: dict | None = None,
                      relax: str = "R0", checks: dict | None = None, pair_index: int | None = None,
                      _internal: bool = False) -> dict:
    """Opposition evaluation on the unified contact geometry (complete pose required, canonical right hand; every
    reported quantity is mirror-invariant, so the handedness of the observed hand does not change the result)."""
    if pinch_type not in opp.PINCH_TYPES:
        raise ValueError(pinch_type)
    if finger not in con.CFG["pinch_types"][pinch_type]["fingers"]:
        raise ValueError(f"{pinch_type} pinch is defined for {con.CFG['pinch_types'][pinch_type]['fingers']}")
    ck = effective_checks_v1(pinch_type, checks)
    res = model.forward(q, "right")
    if not res.valid.all():
        raise ValueError("pinch evaluation requires a complete pose (no missing joints)")
    L = res.landmarks
    fr = _frames(model, q, L, finger)
    G = contact_geometry(fr, finger, pinch_type, pair_index)
    sel = G["sel"]
    gap = sel["c"]["gap_m"]
    in1, in2 = sel["in_patch"]
    tol, pen_max = con.CFG["contact_tolerance_m"], con.CFG["excessive_penetration_m"]
    st = con.contact_from_frames(fr, finger, pinch_type)
    permitted = st.pop("_permitted_bones"); st.pop("_best_point")
    # collisions with everything else (same capsule set as contact.evaluate_contact; permitted bone pairs excluded)
    coll = con._bone_pairs_for_collisions(finger, permitted, relax)
    rad = lambda S: opp.PARAMS["capsules"]["radius_m"]["palm"] if S[0] == "palm" else opp.PARAMS["capsules"]["radius_m"][S[0]][S[1]]
    lab = lambda S: f"{S[0]}{S[1] + 1}" if S[0] != "palm" else f"palm{S[1]}"
    if coll:
        P1 = np.array([L[x[2][0]] for x in coll]); Q1 = np.array([L[x[2][1]] for x in coll])
        P2 = np.array([L[x[3][0]] for x in coll]); Q2 = np.array([L[x[3][1]] for x in coll])
        pen = np.array([rad(x[0]) + rad(x[1]) for x in coll]) - opp.segment_distances(P1, Q1, P2, Q2)
        labels = [f"{lab(x[0])}-{lab(x[1])}" for x in coll]
    else:
        pen, labels = np.zeros(0), []
    kmax = int(np.argmax(pen)) if len(pen) else 0
    max_pen = float(max(0.0, pen[kmax])) if len(pen) else 0.0
    flex = {k: float(q[f"{finger}_{k}_flex"]) for k in ("mcp", "pip", "dip")}
    curl = sum(max(0.0, v) for v in flex.values())
    tilt = opp.sideways_tilt(model, L, finger)
    hook = flex["dip"] - flex["pip"]
    thumb_z = float(min(L[3][2], L[4][2]))
    bnd = bounds or {kk: tuple(v) for kk, v in model.spec.visualization_bounds.items()}
    limits = []
    for j in opp.moving_joints(model, finger, relax):
        lo, hi = bnd[j]
        dl, dh = q[j] - lo, hi - q[j]
        limits.append({"joint": j, "value_rad": float(q[j]), "lower_rad": lo, "upper_rad": hi, "margin_rad": float(min(dl, dh)),
                       "margin_fraction": float(min(dl, dh) / (hi - lo)), "nearer_bound": "lower" if dl <= dh else "upper"})
    lim = min(limits, key=lambda x: x["margin_fraction"])
    S1, S2 = sel["S"]
    f1, f2 = sel["f"]
    pts1, pts2 = S1.sample(f1), S2.sample(f2)
    sampled = float(np.min(np.linalg.norm(pts1[:, None, :] - pts2[None, :, :], axis=2)))
    align = max(sel["alignment"])
    hyper_thr = opp.PARAMS["solver_bounds"]["hyperextension_report_threshold_rad"]
    out = {
        "geometry": GEOMETRY, "opposition_revision": opp.PARAMS["revision"], "provenance": "inferred_from_geometry_model",
        "model_note": "rigid capsules + illustrative patches; no soft-tissue deformation; not a measured contact",
        "finger": finger, "pinch_type": pinch_type, "relaxation": relax,
        "contact_state": st["contact_state"],
        "selected_pair": {"thumb_patch": sel["thumb_patch"], "target_patch": sel["target_patch"], "index": sel["index"],
                          "thumb_bone_link": sel["bones"][0], "target_bone_link": sel["bones"][1]},
        "whole_capsule_gap_m": float(G["whole_gap"]),
        "nearest_bone_pair": st["nearest_bone_pair"],
        "permitted_bone_gap_m": float(gap), "surface_separation_m": float(gap),
        "patch_gap_m": float(gap) if (in1 and in2) else None, "patch_gap_exact": bool(in1 and in2),
        "patch_gap_sampled_m": sampled,
        "patch_gap_sampled_note": "APPROXIMATE (grid-sampled, unsigned; upper bound on the true unsigned patch-to-patch distance)",
        "thumb_point_in_patch": bool(in1), "target_point_in_patch": bool(in2),
        "thumb_contact_local": sel["local"][0], "target_contact_local": sel["local"][1],
        "patch_alignment_rad": float(align), "thumb_alignment_rad": float(sel["alignment"][0]),
        "target_alignment_rad": float(sel["alignment"][1]),
        "contact_point_m": ((sel["c"]["point1"] + sel["c"]["point2"]) / 2).tolist(),
        "contact_direction": sel["c"]["dir"].tolist(),
        "target_flexion_rad": flex, "curl_rad": float(curl), "dip_minus_pip_rad": float(hook), "sideways_tilt_rad": float(tilt),
        "thumb_min_palmar_z_m": thumb_z, "max_penetration_m": max_pen,
        "max_penetration_pair": labels[kmax] if max_pen > 0 else None,
        "penetrating_pairs": [{"pair": labels[i], "depth_m": float(pen[i])}
                              for i in np.nonzero(pen > ck["self_intersection"]["penetration_max_m"])[0]],
        "joint_limits": limits, "min_limit_margin_fraction": lim["margin_fraction"], "limiting_joint": lim["joint"],
        "thumb_hyperextension": {j: float(q[j]) for j in ("thumb_mcp_flex", "thumb_ip_flex") if q[j] < hyper_thr},
        "excessive_interpenetration": bool(G["whole_gap"] < -pen_max),
    }
    out["checks"] = {k: bool(v) for k, v in {
        "contact_on_permitted_patches": st["contact_state"] == "allowed_contact",
        "surface_contact": abs(gap - ck["surface_contact"].get("target_m", 0.0)) <= ck["surface_contact"]["abs_max_m"],
        "patch_alignment": align <= ck["patch_alignment"]["max_rad"],
        "no_hook": hook <= ck["no_hook"]["dip_minus_pip_max_rad"],
        "curl_within_limit": curl <= ck["curl"]["max_rad"],
        "sideways_tilt_within_limit": abs(tilt) <= ck["sideways_tilt"]["abs_max_rad"],
        "no_self_intersection": max_pen <= ck["self_intersection"]["penetration_max_m"],
        "within_limit_margin": lim["margin_fraction"] >= ck["limit_margin"]["min_fraction"],
        "thumb_palmar": thumb_z >= ck["thumb_palmar"]["min_z_m"],
    }.items()}
    out["passes_provisional_checks"] = all(out["checks"].values())
    if _internal:
        out["_G"], out["_pen"], out["_L"], out["_ck"] = G, pen, L, ck
    return out


def constraint_vector_v1(m: dict, finger: str, q: dict, relax: str) -> tuple[np.ndarray, list[str], np.ndarray]:
    """Inequalities g >= 0 for contact-v1 (natural units), their labels and normalisation scales."""
    ck, G, pen = m["_ck"], m["_G"], m["_pen"]
    sel = G["sel"]
    gap = sel["c"]["gap_m"] - ck["surface_contact"].get("target_m", 0.0)
    D10 = math.radians(10)
    g, labels, sc = [], [], []

    def add(v, lab, s):
        g.append(float(v)); labels.append(lab); sc.append(s)
    add(ck["surface_contact"]["abs_max_m"] - gap, "surface_contact", 1e-3)
    add(ck["surface_contact"]["abs_max_m"] + gap, "surface_contact", 1e-3)
    for side, (S, loc) in enumerate(zip(sel["S"], sel["local"])):
        for v, s_ in patch_constraints(S, loc):
            add(v, "contact_on_permitted_patches", s_)
        add(ck["patch_alignment"]["max_rad"] - sel["alignment"][side], "patch_alignment", D10)
    add(G["other_min_gap"] - sel["c"]["gap_m"], "contact_on_permitted_patches", 1e-3)     # selected pair is the nearest
    add(ck["no_hook"]["dip_minus_pip_max_rad"] - m["dip_minus_pip_rad"], "no_hook", D10)
    add(ck["curl"]["max_rad"] - m["curl_rad"], "curl_within_limit", D10)
    add(ck["sideways_tilt"]["abs_max_rad"] - m["sideways_tilt_rad"], "sideways_tilt_within_limit", D10)
    add(ck["sideways_tilt"]["abs_max_rad"] + m["sideways_tilt_rad"], "sideways_tilt_within_limit", D10)
    L = m["_L"]
    add(float(L[3][2]) - ck["thumb_palmar"]["min_z_m"], "thumb_palmar", 1e-3)
    add(float(L[4][2]) - ck["thumb_palmar"]["min_z_m"], "thumb_palmar", 1e-3)
    for v in ck["self_intersection"]["penetration_max_m"] - pen:
        add(v, "no_self_intersection", 1e-3)
    if relax == "R2":
        for o in opp.LONG:
            if o != finger:
                add(ck["no_hook"]["dip_minus_pip_max_rad"] - (q[f"{o}_dip_flex"] - q[f"{o}_pip_flex"]), "no_hook(non-target)", D10)
    return np.array(g), labels, np.array(sc)


def solve_pinch_constrained_v1(model: HandModel, finger: str, pinch_type: str = "pulp", relax: str = "R0",
                               bounds: dict | None = None, seed: int = 0, max_evals: int = 6000, checks: dict | None = None,
                               n_samples: int = 40, init=None, feas_tol: float = 1e-6, pair_index: int | None = None) -> dict:
    """Two-phase SLSQP (same engine as opposition.solve_pinch_constrained) with the contact-v1 checks as constraints.
    For pinch types with several permitted pairs (lateral) every pair is tried unless pair_index is given; the most
    feasible result is returned (ties: smaller preference)."""
    spec_pairs = con.CFG["pinch_types"][pinch_type]["permitted_pairs"]
    idxs = [pair_index] if pair_index is not None else list(range(len(spec_pairs)))
    best = None
    for pi in idxs:
        r = _solve_one(model, finger, pinch_type, relax, bounds, seed, max_evals // len(idxs), checks, n_samples, init, feas_tol, pi)
        key = (0 if r["feasible"] else 1, r["max_violation_normalised"], r["preference"])
        if best is None or key < best[0]:
            best = (key, r)
    return best[1]


def _solve_one(model, finger, pinch_type, relax, bounds, seed, max_evals, checks, n_samples, init, feas_tol, pair_index):
    ck = effective_checks_v1(pinch_type, checks)
    bnd = bounds or {k: tuple(v) for k, v in model.spec.visualization_bounds.items()}
    js = opp.moving_joints(model, finger, relax)
    base = opp.base_pose(model, finger, relax)
    mf = ck["limit_margin"]["min_fraction"] + 1e-6
    lo = np.array([bnd[j][0] + mf * (bnd[j][1] - bnd[j][0]) for j in js])
    hi = np.array([bnd[j][1] - mf * (bnd[j][1] - bnd[j][0]) for j in js])
    o = opp.PARAMS["objective"]
    cache: dict = {}
    counter = {"n": 0, "max": max_evals}

    def ev(x):
        key = np.asarray(x, float).tobytes()
        if key in cache:
            return cache[key]
        if counter["n"] >= counter["max"]:
            raise opp.BudgetExceeded()
        counter["n"] += 1
        q = {**base, **dict(zip(js, np.clip(x, lo, hi)))}
        try:
            m = evaluate_pinch_v1(model, q, finger, pinch_type, bnd, relax, ck, pair_index, _internal=True)
            g, labels, sc = constraint_vector_v1(m, finger, q, relax)
            g = g - SAFETY_MARGIN                 # aim strictly inside every constraint (stricter, never looser)
            pref = (m["patch_alignment_rad"] / o["angle_scale_rad"]) ** 2
        except DegenerateGeometry:
            g, labels, sc, pref = np.full(1, -1.0), ["degenerate_geometry"], np.ones(1), 1e6
        mid, half = 0.5 * (lo + hi), 0.5 * (hi - lo)
        pref += o["regulariser_weight"] * float(np.sum(((np.asarray(x) - mid) / half) ** 2))
        cache[key] = (pref, g / sc, g, labels)
        return cache[key]

    r = opp.two_phase_slsqp(ev, lo, hi, seed, n_samples, init, feas_tol, counter)
    x = r["x"]
    _, gs, g, labels = ev(x)
    q = {**base, **dict(zip(js, np.clip(x, lo, hi)))}
    rep = opp.violation_report(g + SAFETY_MARGIN, labels)       # violations of the ACTUAL checks (margin removed)
    final = evaluate_pinch_v1(model, q, finger, pinch_type, bnd, relax, ck)      # same selection as external callers
    return {"q": {k: float(v) for k, v in q.items()},
            "feasible": bool(final["passes_provisional_checks"]),    # authoritative: the evaluation itself
            "violations": rep, "max_violation_normalised": float(max(0.0, -np.min(gs))), "preference": float(ev(x)[0]),
            "evaluations": counter["n"], "termination": r["termination"], "seed": seed, "max_evals": counter["max"],
            "solver": "slsqp-2phase", "geometry": GEOMETRY, "pair_index": pair_index}


def objective_v1(model: HandModel, q: dict, finger: str, pinch_type: str = "pulp", bounds: dict | None = None,
                 relax: str = "R0", checks: dict | None = None, pair_index: int | None = None) -> float:
    """Heuristic-solver cost on contact-v1: sum of squared normalised constraint violations + alignment preference +
    centred regulariser (same weights as the sphere-v0 objective). Not a comfort or validity model."""
    o = opp.PARAMS["objective"]
    bnd = bounds or model.spec.visualization_bounds
    try:
        m = evaluate_pinch_v1(model, q, finger, pinch_type, bounds, relax, checks, pair_index, _internal=True)
    except DegenerateGeometry:
        return 1e9
    g, _, sc = constraint_vector_v1(m, finger, q, relax)
    J = float(np.sum(np.minimum(g / sc, 0.0) ** 2)) + (m["patch_alignment_rad"] / o["angle_scale_rad"]) ** 2 * 0.1
    J += o["regulariser_weight"] * sum(((q[j] - 0.5 * (bnd[j][0] + bnd[j][1])) / (0.5 * (bnd[j][1] - bnd[j][0]))) ** 2
                                       for j in opp.pinch_joints(model, finger))
    return J
