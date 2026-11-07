"""Forward kinematics — reference implementation of spec/hand_model.json.

Units: metres, radians. Landmarks follow the MediaPipe 21-point indexing.
Missing joint values (None / NaN / absent key) are *never* substituted: every
landmark downstream of a missing joint is reported invalid (NaN, valid=False).
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
from typing import Mapping, Sequence
import numpy as np

from .spec import HandSpec, load_spec
from .rotations import rot, basis_from, quat_to_matrix, MIRROR_X

N_LANDMARKS = 21


@dataclass
class FKResult:
    landmarks: np.ndarray            # (21, 3) world coordinates, NaN where invalid
    valid: np.ndarray                # (21,) bool
    frames: dict[str, tuple[np.ndarray, np.ndarray]] = field(default_factory=dict)  # name -> (R, p) in world
    handedness: str = "right"

    @property
    def frame_chirality(self) -> str:
        return "right-handed (proper rotations)" if self.handedness == "right" else "left-handed (reflected, det -1)"

    def wrist_relative(self) -> np.ndarray:
        return self.landmarks - self.landmarks[0]


def _is_missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def rotation_angle(r: Mapping, qd: Mapping) -> float | None:
    """Angle of one rotation entry, or None if any joint it depends on is missing.
    Canonical form: {"axis", "joint", "sign"}            -> sign * q[joint]
    General form:   {"axis", "terms": [{"joint", "coef"}], "offset"} -> offset + sum(coef * q[joint])
    (general form is used by experimental variants: fixed axis tilts and coupled rotations)."""
    if "joint" in r:
        v = qd.get(r["joint"])
        return None if _is_missing(v) else r["sign"] * float(v)
    a = float(r.get("offset", 0.0))
    for t in r.get("terms", []):
        v = qd.get(t["joint"])
        if _is_missing(v):
            return None
        a += float(t["coef"]) * float(v)
    return a


class HandModel:
    def __init__(self, spec: HandSpec | None = None):
        self.spec = spec or load_spec()
        self.joint_names = self.spec.joint_names
        # rest bases depend only on the spec: compute once (identical arithmetic, cached)
        self._bases = {ch["name"]: basis_from(ch["rest_y"], ch["rest_z_hint"]) for ch in self.spec.chains}

    # ---- joint vector helpers -------------------------------------------------
    def to_dict(self, q) -> dict[str, float | None]:
        if isinstance(q, Mapping):
            return {n: q.get(n) for n in self.joint_names}
        arr = list(q)
        if len(arr) not in (20, 22):
            raise ValueError("joint vector must have 20 or 22 entries")
        out = {n: (None if _is_missing(float(v)) else float(v)) for n, v in zip(self.joint_names, arr)}
        if len(arr) == 20:
            out.update({n: None for n in self.spec.wrist_joint_names})
        return out

    def to_array(self, q) -> np.ndarray:
        d = self.to_dict(q)
        return np.array([np.nan if d[n] is None else d[n] for n in self.joint_names])

    def preset(self, name: str) -> dict[str, float]:
        return dict(self.spec.presets[name])

    def clamp_to_visualization_bounds(self, q) -> dict[str, float | None]:
        """UI helper only. Never use for benchmark evaluation (bounds are not anatomical)."""
        lim = self.spec.visualization_bounds
        return {n: (None if v is None else min(max(v, lim[n][0]), lim[n][1])) for n, v in self.to_dict(q).items()}

    # ---- forward kinematics ---------------------------------------------------
    def forward(self, q, handedness: str = "right", wrist_enabled: bool = False,
                calibration: Mapping | None = None, root: Mapping | None = None,
                ring_mount: Mapping | None = None) -> FKResult:
        """ring_mount: optional HYPOTHETICAL {chain, link, offset_fraction}; the real ring placement is UNDECIDED,
        so no ring frame 'R' is produced unless a mount is passed explicitly."""
        if handedness not in ("right", "left"):
            raise ValueError("handedness must be 'right' or 'left'")
        qd = self.to_dict(q)
        cal = calibration or {}
        scale = float(cal.get("scale", 1.0))
        seg_override = cal.get("segment_lengths", {}) or {}

        L = np.full((N_LANDMARKS, 3), np.nan)
        V = np.zeros(N_LANDMARKS, dtype=bool)
        frames: dict[str, tuple[np.ndarray, np.ndarray]] = {}

        # wrist / palm frame (canonical right-hand coordinates, forearm frame)
        R_palm = np.eye(3)
        palm_ok = True
        if wrist_enabled:
            for r in self.spec.raw["wrist"]["rotations"]:
                a = rotation_angle(r, qd)
                if a is None:
                    palm_ok = False
                    break
                R_palm = R_palm @ rot(r["axis"], a)
        L[0] = 0.0
        V[0] = True
        frames["forearm"] = (np.eye(3), np.zeros(3))
        if palm_ok:
            frames["palm"] = (R_palm.copy(), np.zeros(3))

        for ch in self.spec.chains:
            if not palm_ok:
                break
            name = ch["name"]
            lengths = seg_override.get(name) or [lk["length"] for lk in ch["links"]]
            R = R_palm @ self._bases[name]
            p = R_palm @ (scale * np.asarray(ch["base_position"], dtype=float))
            L[ch["base_landmark"]] = p
            V[ch["base_landmark"]] = True
            frames[f"{name}.base"] = (R.copy(), p.copy())
            for k, lk in enumerate(ch["links"]):
                ok = True
                for r in lk["rotations"]:
                    a = rotation_angle(r, qd)
                    if a is None:
                        ok = False
                        break
                    R = R @ rot(r["axis"], a)
                if not ok:
                    break  # this and all distal landmarks remain invalid
                frames[f"{name}.{k}"] = (R.copy(), p.copy())
                p = p + R @ np.array([0.0, scale * float(lengths[k]), 0.0])
                L[lk["landmark"]] = p
                V[lk["landmark"]] = True

        if ring_mount:
            key = f"{ring_mount['chain']}.{int(ring_mount['link'])}"
            if key in frames:
                ch = next(c for c in self.spec.chains if c["name"] == ring_mount["chain"])
                lengths = seg_override.get(ch["name"]) or [lk["length"] for lk in ch["links"]]
                Rr, pr = frames[key]
                off = scale * lengths[int(ring_mount["link"])] * float(ring_mount["offset_fraction"])
                frames["R"] = (Rr.copy(), pr + Rr @ np.array([0.0, off, 0.0]))

        # handedness mirror then root transform
        R_root = np.eye(3)
        t_root = np.zeros(3)
        if root:
            if "quaternion_wxyz" in root:
                R_root = quat_to_matrix(root["quaternion_wxyz"])
            t_root = np.asarray(root.get("position", [0, 0, 0]), dtype=float)
        M = MIRROR_X if handedness == "left" else np.eye(3)
        Lw = (R_root @ (M @ L.T)).T + t_root
        Lw[~V] = np.nan
        # Frame axes are reported as anatomical columns (radial, distal, palmar) in world coordinates.
        # For a left hand this is R_root @ M @ R: an explicitly reflected, left-handed basis (det = -1).
        fw = {}
        for k, (Rf, pf) in frames.items():
            fw[k] = (R_root @ M @ Rf, R_root @ (M @ pf) + t_root)
        return FKResult(landmarks=Lw, valid=V, frames=fw, handedness=handedness)

    def segment_lengths(self, res: FKResult) -> dict[tuple[int, int], float]:
        out = {}
        for a, b in self.spec.edges:
            if res.valid[a] and res.valid[b]:
                out[(a, b)] = float(np.linalg.norm(res.landmarks[a] - res.landmarks[b]))
        return out
