"""Contact-surface model and contact-location evaluation (M3b). Mirrored in web/src/core/contact.ts.

Geometry: every phalanx is a capsule (segment between its two landmarks + radius from spec/opposition.json). Each bone
carries a local anatomical frame (t, n, b) and configurable, versioned contact PATCHES (spec/contact_surfaces.json):
  side patch: axial fraction s in [s_min, s_max], angle phi (from n toward b) within phi_half_width of phi_center
  cap patch : distal hemispherical cap, direction within cone_half_angle of t
For a pinch type the spec lists the PERMITTED patch pairs. The evaluation reports, among other things, whether the actual
nearest contact between thumb and target bones falls on a permitted patch pair.

Everything here is INFERRED from the geometry model (provenance "inferred_from_geometry_model"); with 21 skeletal landmarks
surface contact is not observable. Patch dimensions are illustrative; no anatomical thresholds are implied. All geometry is
evaluated on the canonical right hand; wrist-relative diagnostics are reported in the requested hand's coordinates.
"""
from __future__ import annotations
import json
import math
from dataclasses import dataclass
from pathlib import Path
import numpy as np

from .kinematics import HandModel
from .opposition import CHAIN_LM, LONG, PARAMS as OPP_PARAMS, segment_distances, moving_chains, base_pose  # noqa: F401

CFG = json.loads((Path(__file__).resolve().parents[2] / "spec" / "contact_surfaces.json").read_text())
FD_H = 1e-6


def _unit(v):
    return v / np.linalg.norm(v)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


@dataclass(frozen=True)
class BoneFrame:
    chain: str
    link: int
    A: np.ndarray          # proximal landmark
    B: np.ndarray          # distal landmark
    r: float
    t: np.ndarray
    n: np.ndarray
    b: np.ndarray


def bone_frame(model: HandModel, q: dict, L: np.ndarray, chain: str, link: int) -> BoneFrame:
    lm = CHAIN_LM[chain]
    A, B = L[lm[link]], L[lm[link + 1]]
    t = _unit(B - A)
    j = CFG["bone_flexion_joint"][chain][link]
    dp = model.forward({**q, j: q[j] + FD_H}, "right").landmarks[lm[link + 1]]
    dm = model.forward({**q, j: q[j] - FD_H}, "right").landmarks[lm[link + 1]]
    g = dp - dm
    n = _unit(g - np.dot(g, t) * t)
    return BoneFrame(chain, link, A, B, float(OPP_PARAMS["capsules"]["radius_m"][chain][link]), t, n, np.cross(t, n))


@dataclass(frozen=True)
class ContactSurface:
    """A configurable contact patch on one bone (see module docstring)."""
    name: str
    chain: str
    link: int
    kind: str
    params: dict

    @staticmethod
    def from_config(name: str, target: str) -> "ContactSurface":
        p = CFG["patches"][name]
        chain = target if p["bone"][0] == "TARGET" else p["bone"][0]
        return ContactSurface(name, chain, int(p["bone"][1]), p["kind"], {k: v for k, v in p.items() if k not in ("bone", "kind", "note")})

    def local(self, f: BoneFrame, s: float, d: np.ndarray) -> dict:
        """Local description of the surface point at axial parameter s (clamped to [0,1]) in outward direction d."""
        if s >= 1.0 - 1e-12 and np.dot(d, f.t) > 1e-9:
            region = "distal_cap"
        elif s <= 1e-12 and np.dot(d, f.t) < -1e-9:
            region = "proximal_cap"
        else:
            region = "side"
        dp = d - np.dot(d, f.t) * f.t
        phi = math.atan2(float(np.dot(dp, f.b)), float(np.dot(dp, f.n))) if np.linalg.norm(dp) > 1e-12 else 0.0
        cap_angle = math.acos(max(-1.0, min(1.0, float(np.dot(d, f.t)))))
        return {"region": region, "s": float(s), "phi_rad": phi, "angle_from_axis_rad": cap_angle}

    def contains(self, loc: dict) -> bool:
        p = self.params
        if self.kind == "side":
            return (loc["region"] == "side" and p["s_min"] - 1e-9 <= loc["s"] <= p["s_max"] + 1e-9
                    and abs(_wrap(loc["phi_rad"] - p["phi_center"])) <= p["phi_half_width"] + 1e-12)
        if self.kind == "cap":
            return loc["region"] == "distal_cap" and loc["angle_from_axis_rad"] <= p["cone_half_angle"] + 1e-12
        raise ValueError(self.kind)

    def center_normal(self, f: BoneFrame) -> np.ndarray:
        if self.kind == "cap":
            return f.t
        pc = self.params["phi_center"]
        return math.cos(pc) * f.n + math.sin(pc) * f.b

    def sample(self, f: BoneFrame) -> np.ndarray:
        """Surface points of the patch (for the sampled patch-to-patch distance)."""
        smp = CFG["sampling"]
        if self.kind == "side":
            p = self.params
            ss = np.linspace(p["s_min"], p["s_max"], smp["side_axial"])
            ph = np.linspace(p["phi_center"] - p["phi_half_width"], p["phi_center"] + p["phi_half_width"], smp["side_angular"])
            S, P = np.meshgrid(ss, ph, indexing="ij")
            axis = f.A[None, None, :] + S[..., None] * (f.B - f.A)[None, None, :]
            dirs = np.cos(P)[..., None] * f.n + np.sin(P)[..., None] * f.b
            return (axis + f.r * dirs).reshape(-1, 3)
        th = np.linspace(0.0, self.params["cone_half_angle"], smp["cap_polar"])
        az = np.linspace(0.0, 2 * math.pi, smp["cap_azimuth"], endpoint=False)
        T, Z = np.meshgrid(th, az, indexing="ij")
        dirs = np.cos(T)[..., None] * f.t + np.sin(T)[..., None] * (np.cos(Z)[..., None] * f.n + np.sin(Z)[..., None] * f.b)
        return (f.B + f.r * dirs).reshape(-1, 3)


def capsule_contact(f1: BoneFrame, f2: BoneFrame) -> dict:
    """Exact nearest contact between two capsules: axis parameters, outward direction (1 -> 2), signed gap, surface points."""
    P1, Q1, P2, Q2 = f1.A, f1.B, f2.A, f2.B
    d1, d2, r = Q1 - P1, Q2 - P2, P1 - P2
    a, e, ff, c, bb = d1 @ d1, d2 @ d2, d2 @ r, d1 @ r, d1 @ d2
    clamp = lambda x: min(max(x, 0.0), 1.0)
    den = a * e - bb * bb
    if den > 1e-12 * a * e:
        s = clamp((bb * ff - c * e) / den)
        t = (bb * s + ff) / e
        if t < 0:
            t, s = 0.0, clamp(-c / a)
        elif t > 1:
            t, s = 1.0, clamp((bb - c) / a)
    else:
        # (near-)parallel axes: the distance is constant over the overlap; use the MIDPOINT of the overlapping interval
        u = d1 / math.sqrt(a)
        lo2, hi2 = sorted(((P2 - P1) @ u, (Q2 - P1) @ u))
        lo, hi = max(0.0, lo2), min(math.sqrt(a), hi2)
        x = 0.5 * (lo + hi) if lo <= hi else (0.0 if hi2 < 0 else math.sqrt(a))
        s = clamp(x / math.sqrt(a))
        t = clamp(((P1 + s * d1 - P2) @ d2) / e)
    C1, C2 = P1 + s * d1, P2 + t * d2
    v = C2 - C1
    dist = float(np.linalg.norm(v))
    d = v / dist if dist > 1e-12 else f1.n
    return {"s1": float(s), "s2": float(t), "dir": d, "axis_distance_m": dist, "gap_m": dist - (f1.r + f2.r),
            "point1": C1 + f1.r * d, "point2": C2 - f2.r * d}


def _angle(a, b):
    return math.acos(max(-1.0, min(1.0, float(np.dot(_unit(a), _unit(b))))))


def _bone_pairs_for_collisions(finger: str, permitted: set, relax: str) -> list[tuple]:
    caps = OPP_PARAMS["capsules"]
    mov = set(moving_chains(finger, relax))
    segs = [(ch, k) for ch in CHAIN_LM for k in range(3)] + [("palm", i) for i in range(len(caps["palm_edges"]))]
    out = []
    lm_of = lambda S: ((CHAIN_LM[S[0]][S[1]], CHAIN_LM[S[0]][S[1] + 1]) if S[0] != "palm" else tuple(caps["palm_edges"][S[1]]))
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            A, B = segs[i], segs[j]
            if not ({A[0], B[0]} & mov) or set(lm_of(A)) & set(lm_of(B)):
                continue
            if "palm" in (A[0], B[0]) and any((S[0] == "thumb" and S[1] == 0) or (S[0] in LONG and S[1] == 0) for S in (A, B)):
                continue
            if frozenset((A, B)) in permitted:
                continue
            out.append((A, B, lm_of(A), lm_of(B)))
    return out


def evaluate_contact(model: HandModel, q: dict, finger: str, pinch_type: str = "pulp", handedness: str = "right",
                     relax: str = "R0") -> dict:
    """Contact-location evaluation for a pinch between the thumb and `finger` (complete pose required)."""
    spec = CFG["pinch_types"][pinch_type]
    if finger not in spec["fingers"]:
        raise ValueError(f"{pinch_type} pinch is defined for {spec['fingers']}")
    res = model.forward(q, "right")
    if not res.valid.all():
        raise ValueError("contact evaluation requires a complete pose")
    L = res.landmarks
    frames = {(ch, k): bone_frame(model, q, L, ch, k) for ch in ("thumb", finger) for k in range(3)}
    mirror = np.array([-1.0, 1, 1]) if handedness == "left" else np.ones(3)

    state = contact_from_frames(frames, finger, pinch_type, mirror)
    permitted_bones = state.pop("_permitted_bones")
    # collisions with other structures, excluding the permitted contact bone pairs
    seg_pts = lambda lms: (L[lms[0]], L[lms[1]])
    coll = _bone_pairs_for_collisions(finger, permitted_bones, relax)
    worst = []
    if coll:
        P1 = np.array([L[x[2][0]] for x in coll]); Q1 = np.array([L[x[2][1]] for x in coll])
        P2 = np.array([L[x[3][0]] for x in coll]); Q2 = np.array([L[x[3][1]] for x in coll])
        rad = lambda S: OPP_PARAMS["capsules"]["radius_m"]["palm"] if S[0] == "palm" else OPP_PARAMS["capsules"]["radius_m"][S[0]][S[1]]
        rs = np.array([rad(x[0]) + rad(x[1]) for x in coll])
        pen = rs - segment_distances(P1, Q1, P2, Q2)
        lab = lambda S: f"{S[0]}{S[1] + 1}" if S[0] != "palm" else f"palm{S[1]}"
        worst = [{"pair": f"{lab(coll[i][0])}-{lab(coll[i][1])}", "penetration_m": float(pen[i])}
                 for i in np.argsort(-pen)[:5] if pen[i] > OPP_PARAMS["checks"]["self_intersection"]["penetration_max_m"]]
    mid = np.array(state["_best_point"])
    del state["_best_point"]
    return {"provenance": "inferred_from_geometry_model", "config_version": CFG["version"], "pinch_type": pinch_type,
            "finger": finger, "handedness": handedness, **state, "collisions_excluding_permitted": worst,
            "diagnostics": {"contact_point_wrist_relative_m": mid.tolist(), "distance_from_wrist_m": float(np.linalg.norm(mid)),
                            "note": "wrist-relative position is a diagnostic only, not a validity criterion"}}


def contact_from_frames(frames: dict, finger: str, pinch_type: str, mirror=np.ones(3)) -> dict:
    """Contact state from bone frames {(chain, link): BoneFrame} for the thumb and target (pure geometry; unit-testable)."""
    spec = CFG["pinch_types"][pinch_type]
    tol, pen_max = CFG["contact_tolerance_m"], CFG["excessive_penetration_m"]
    # all thumb x target bone contacts (which segments participate)
    allc = []
    for k1 in range(3):
        for k2 in range(3):
            c = capsule_contact(frames[("thumb", k1)], frames[(finger, k2)])
            allc.append(((k1, k2), c))
    nearest_bones, nearest = min(allc, key=lambda x: x[1]["gap_m"])
    participating = [{"thumb_link": k1, "target_link": k2, "gap_m": c["gap_m"]} for (k1, k2), c in allc if c["gap_m"] <= tol]

    pairs, permitted_bones = [], set()
    for pa, pb in spec["permitted_pairs"]:
        S1, S2 = ContactSurface.from_config(pa, finger), ContactSurface.from_config(pb, finger)
        f1, f2 = frames[(S1.chain, S1.link)], frames[(S2.chain, S2.link)]
        permitted_bones.add(frozenset(((S1.chain, S1.link), (S2.chain, S2.link))))
        c = capsule_contact(f1, f2)
        l1, l2 = S1.local(f1, c["s1"], c["dir"]), S2.local(f2, c["s2"], -c["dir"])
        pts1, pts2 = S1.sample(f1), S2.sample(f2)
        dmin = float(np.min(np.linalg.norm(pts1[:, None, :] - pts2[None, :, :], axis=2)))
        pairs.append({
            "thumb_patch": pa, "target_patch": pb, "thumb_bone": [S1.chain, S1.link], "target_bone": [S2.chain, S2.link],
            "capsule_gap_m": c["gap_m"],
            "thumb_contact_local": l1, "target_contact_local": l2,
            "thumb_point_in_patch": S1.contains(l1), "target_point_in_patch": S2.contains(l2),
            "thumb_normal_vs_patch_center_rad": _angle(c["dir"], S1.center_normal(f1)),
            "target_normal_vs_patch_center_rad": _angle(-c["dir"], S2.center_normal(f2)),
            "patch_min_distance_m": dmin,
            "contact_point_hand_m": ((c["point1"] + c["point2"]) / 2 * mirror).tolist(),
        })
    nearest_is_permitted_bone = frozenset((("thumb", nearest_bones[0]), (finger, nearest_bones[1]))) in permitted_bones
    best = min(pairs, key=lambda p: p["capsule_gap_m"])
    on_patches = [p for p in pairs if p["thumb_point_in_patch"] and p["target_point_in_patch"] and p["capsule_gap_m"] <= tol]
    if nearest["gap_m"] > tol:
        state = "no_contact"
    elif nearest["gap_m"] < -pen_max:
        state = "excessive_penetration"
    elif nearest_is_permitted_bone and on_patches and min(p["capsule_gap_m"] for p in on_patches) <= nearest["gap_m"] + 1e-12:
        state = "allowed_contact"
    else:
        state = "wrong_surface"

    return {"contact_state": state,
            "nearest_bone_pair": {"thumb_link": nearest_bones[0], "target_link": nearest_bones[1], "gap_m": nearest["gap_m"],
                                  "permitted": nearest_is_permitted_bone},
            "participating_segments": participating, "permitted_pairs": pairs,
            "excessive_interpenetration": bool(nearest["gap_m"] < -pen_max),
            "_permitted_bones": permitted_bones, "_best_point": best["contact_point_hand_m"]}

