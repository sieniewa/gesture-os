"""Versioned LEGACY v0.2 kinematics (regression reference only; not used by active development).

The original archived code lives verbatim in legacy/v0.2/ and is only ever executed in a separate process.
This module re-implements it in the CURRENT anatomical frame through an explicit coordinate conversion:

  legacy frame : origin at the wrist landmark (after its palm-to-wrist transform), +X radial, +Y distal, +Z DORSAL
  current frame: origin at the wrist landmark,                                      +X radial, +Y distal, +Z PALMAR
  conversion   : p_current = S @ p_legacy,  S = diag(1, 1, -1)   <- an explicit REFLECTION (det -1), never a rotation

Under S: S Rz(a) S = Rz(a) and S Rx(-t) S = Rx(t). Hence
  long fingers : legacy Rz(splay + q_abd) Rx(-q_flex)  ->  Rz(splay + q_abd) Rx(q_flex)      (identical to the current model)
  thumb CMC    : legacy Rz(base + q00) Rx(-q01)       ->  Rz(base + q00) Rx(q01)           (current: Rz(cmc_flex) Rx(cmc_abd))
  thumb MCP/IP : legacy Rx(-q)                         ->  Rx(q)  (palmar hinge)            (current: Rz(q), in-plane hinge)
  wrist        : legacy Rz(dev) Rx(-flex)              ->  Rz(dev) Rx(flex)                 (current: Rz(-dev) Rx(flex))

Legacy applies the left-hand X mirror BEFORE the wrist rotation, so legacy +deviation always moves toward world -X:
anatomically ULNAR for a right hand but RADIAL for a left hand. The current model reflects the whole hand (wrist
included), so its joint semantics are handedness-independent. legacy_q_to_current therefore maps wrist deviation with
sign -1 (right) / +1 (left). Legacy flexion is unaffected (the X mirror commutes with Rx).
"""
from __future__ import annotations
import math
import numpy as np

S = np.diag([1.0, 1.0, -1.0])
PALM_OFFSET_M = 0.060
MCP_PALM_M = {"index": (0.026, 0.028, 0.0), "middle": (0.008, 0.037, 0.0), "ring": (-0.011, 0.032, 0.0), "little": (-0.029, 0.021, 0.0)}
SEGMENTS_M = {"thumb": (0.036, 0.027, 0.026), "index": (0.047, 0.027, 0.020), "middle": (0.052, 0.030, 0.021),
              "ring": (0.048, 0.028, 0.020), "little": (0.038, 0.021, 0.018)}
THUMB_CMC_PALM_M = (0.033, -0.025, -0.003)
THUMB_DIR = (0.030, 0.021, 0.0)
SPLAY = {"index": -0.10, "middle": -0.025, "ring": 0.04, "little": 0.12}
LONG = ("index", "middle", "ring", "little")


def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def legacy_to_current_points(p_legacy) -> np.ndarray:
    """Explicit reflection of legacy wrist-frame points into the current frame (works for any handedness)."""
    return np.asarray(p_legacy, float) @ S.T


def forward_current_frame(q20, wrist=None, handedness="right") -> np.ndarray:
    """Legacy v0.2 FK re-implemented directly in the current frame. Equals legacy_to_current_points(legacy FK)."""
    q = np.asarray(q20, float)
    w = np.zeros(2) if wrist is None else np.asarray(wrist, float)
    off = np.array([0.0, PALM_OFFSET_M, 0.0])
    p = np.zeros((21, 3))
    p[0] = -off
    p[1] = S @ np.array(THUMB_CMC_PALM_M)
    base = math.atan2(-THUMB_DIR[0], THUMB_DIR[1])
    R = _rz(base + q[0]) @ _rx(q[1])
    a, b, c = SEGMENTS_M["thumb"]
    p[2] = p[1] + R @ [0, a, 0]
    R = R @ _rx(q[2]); p[3] = p[2] + R @ [0, b, 0]
    R = R @ _rx(q[3]); p[4] = p[3] + R @ [0, c, 0]
    for k, f in enumerate(LONG):
        j, i = 4 + 4 * k, 5 + 4 * k
        p[i] = S @ np.array(MCP_PALM_M[f])
        s1, s2, s3 = SEGMENTS_M[f]
        R = _rz(SPLAY[f] + q[j + 1]) @ _rx(q[j])
        p[i + 1] = p[i] + R @ [0, s1, 0]
        R = R @ _rx(q[j + 2]); p[i + 2] = p[i + 1] + R @ [0, s2, 0]
        R = R @ _rx(q[j + 3]); p[i + 3] = p[i + 2] + R @ [0, s3, 0]
    if handedness == "left":
        p[:, 0] *= -1
    Rw = _rz(w[1]) @ _rx(w[0])
    return (p + off) @ Rw.T


# legacy q index -> (current joint name, sign, kinematically_equivalent_in_canonical_model)
LEGACY_Q_MAP = [("thumb_cmc_flex", 1, True), ("thumb_cmc_abd", 1, True), ("thumb_mcp_flex", 1, False), ("thumb_ip_flex", 1, False)]
for _f, _c in (("index", "index"), ("middle", "middle"), ("ring", "ring"), ("little", "pinky")):
    LEGACY_Q_MAP += [(f"{_c}_mcp_flex", 1, True), (f"{_c}_mcp_abd", 1, True), (f"{_c}_pip_flex", 1, True), (f"{_c}_dip_flex", 1, True)]
LEGACY_WRIST_MAP = [("wrist_flex", 1, True), ("wrist_dev", "-1 right / +1 left", True)]


def legacy_q_to_current(q20, wrist=None, handedness: str = "right") -> dict:
    """Map legacy joint values to current named joints. NOTE: legacy q00 ('CMC abduction', in-plane motion) maps to
    current thumb_cmc_flex, and legacy q01 to thumb_cmc_abd; legacy wrist deviation changes sign. Thumb MCP/IP values
    copy over but their hinge axes differ in the current canonical model (non-equivalent)."""
    out = {name: sgn * float(v) for (name, sgn, _), v in zip(LEGACY_Q_MAP, q20)}
    if wrist is not None:
        out.update(convert_legacy_wrist(wrist, handedness))
    return out


NON_EQUIVALENT = [name for name, _, eq in LEGACY_Q_MAP if not eq]


# ----------------------------------------------------------------------------------- versioned wrist conversion (M3b)
from dataclasses import dataclass as _dc


@_dc(frozen=True)
class WristConversion:
    """Explicit, versioned specification of the legacy -> current wrist-angle conversion (no undocumented sign flips)."""
    source_model: str = "gesture-os-handlab-v0.2"
    source_frame: str = "wrist origin, +X radial (canonical right-hand geometry), +Y distal, +Z DORSAL"
    source_rotation: str = "R = Rz(dev) @ Rx(-flex), applied AFTER the left-hand X mirror"
    target_model: str = "gos-handlab-kinematic >= 0.4"
    target_frame: str = "wrist origin, +X radial, +Y distal, +Z PALMAR; left hand = reflection of the whole canonical hand"
    target_rotation: str = "R = Rz(-dev) @ Rx(flex) in the canonical frame, before the handedness reflection"
    derivation: str = ("frame map S = diag(1,1,-1): S Rx(-f) S = Rx(f), S Rz(d) S = Rz(d). Right hand: Rz(d_leg) = Rz(-d_cur) -> "
                       "d_cur = -d_leg. Left hand: legacy applies Rz(d_leg) after the mirror M = diag(-1,1,1); M Rz(d) M = Rz(-d), "
                       "so in canonical coordinates the legacy rotation is Rz(-d_leg) = Rz(-d_cur) -> d_cur = +d_leg. "
                       "Flexion: d_cur = f_leg for both hands (M and S commute with Rx up to the sign handled above).")
    version: int = 1

    def anatomical_direction_of_positive_legacy_deviation(self, handedness: str) -> str:
        return {"right": "ulnar (toward the little finger)", "left": "radial (toward the thumb)"}[handedness]

    def convert(self, legacy_flex: float, legacy_dev: float, handedness: str) -> dict:
        if handedness not in ("right", "left"):
            raise ValueError("handedness must be right or left")
        return {"wrist_flex": float(legacy_flex), "wrist_dev": float(-legacy_dev if handedness == "right" else legacy_dev)}


WRIST_V02 = WristConversion()


def convert_legacy_wrist(legacy_wrist, handedness: str, source_model: str = "gesture-os-handlab-v0.2") -> dict:
    if source_model != WRIST_V02.source_model:
        raise ValueError(f"no wrist conversion defined for source model {source_model!r}")
    return WRIST_V02.convert(legacy_wrist[0], legacy_wrist[1], handedness)
