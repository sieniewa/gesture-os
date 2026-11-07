"""Effective (observable) thumb joint-axis parameterisation (M4). Experimental; the canonical 20-DOF model is unchanged.

WHY. In the M3a corrected construction (thumb_variants.py) the thumb chain is
    CMC:  T0 . Rz(q_cf) . Rx(q_ca) . Rx(alpha) . Ry(beta + k*q_cf)
    MCP:  [Rx(q_ma)]  . Ry(gamma) Rz(q_mcp) Ry(-gamma)          ([..] = Ec only, experimental x00)
    IP :                Ry(gamma) Rz(q_ip)  Ry(-gamma)
Every link points along its local +y, and Ry is a rotation about that bone axis. Two exact identities follow:
  (1) Rx(q_ca) Rx(alpha) = Rx(q_ca + alpha): alpha is a GAUGE of the CMC-abduction zero (indistinguishable from an offset
      of every q_ca) unless an independent reference pose anchors that zero.
  (2) Without the Ec x00 joint, Ry(beta) Ry(gamma) = Ry(beta + gamma) and a trailing Ry about the bone axis never moves a
      landmark: landmarks (and capsule geometry) depend on beta and gamma ONLY through beta + gamma. In Ec, beta enters
      separately only through the x00 axis direction, i.e. only when q_ma != 0 is observed.
This is the beta/gamma confound found numerically in M3b (corr -0.96 with Ec; exact for Bc).

WHAT. The effective representation fits what landmarks can see. All angles in radians, frames as in thumb_variants.py:
  parent-bone local frame : the link frame BEFORE the joint rotation (y = parent bone axis, z = palmar hinge reference)
  hinge axis direction    : u = Ry(tilt) . Rx(incl) . z  -> tilt about the parent bone axis, incl toward the bone axis
                            (incl = 0: hinge perpendicular to the bone, the legacy family)
  hinge pivot             : the joint landmark (parent bone end). With skeletal landmarks the pivot IS the observed point;
                            a pivot offset is not representable in GOS-Hand-1 and is not fitted (reported as a gauge)
  zero-angle definition   : q = 0 at the parent's rest direction rotated by zero_offset about u; zero_offset is a GAUGE of
                            the per-frame joint angle (fixed at 0 unless a reference pose anchors it)
  MCP and IP              : individual hinges (mcp_tilt/incl, ip_tilt/incl)
  coupled CMC axial rot.  : optional axial_k: Ry(axial_k * q_cmc_flex) at the CMC, applied to every distal axis
  CMC abduction zero      : cmc_abd_zero (legacy alpha), a gauge unless anchored
  Ec only                 : mcp_abd_tilt, the x00 axis direction u = Ry(mcp_abd_tilt) . x
Handedness: parameters are defined on the canonical right hand; a left hand is the reflection diag(-1,1,1) of the
right-hand landmarks (joint angles and axis parameters are handedness-independent; no frame is ever converted to a
quaternion).

LEGACY. legacy alpha/beta/gamma/k_flex map EXACTLY (landmark-identical) to
  cmc_abd_zero = alpha, mcp_tilt = ip_tilt = beta + gamma, incl = 0, axial_k = k_flex, mcp_abd_tilt = beta (Ec),
and the inverse is not unique (beta - gamma is unobservable): `to_legacy` fixes the gauge gamma := gamma_ref.

DISCRETE GAUGE. Each hinge also has an exact sign symmetry (tilt, incl, q) ~ (tilt + pi, -incl, -q); `canonical()` picks
one representative (incl+pi with -q is a second, equivalent sign symmetry). Report fitted axes only after canonicalisation.
"""
from __future__ import annotations
import copy
import json
import math
from dataclasses import dataclass, asdict, replace
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CONSTRUCTION = "m4-effective-axis-v1"
PARAM_NAMES = ("cmc_abd_zero", "axial_k", "mcp_tilt", "mcp_incl", "ip_tilt", "ip_incl", "mcp_zero", "ip_zero", "mcp_abd_tilt")
GAUGE_PARAMS = ("cmc_abd_zero", "mcp_zero", "ip_zero")          # confounded with joint-angle offsets unless anchored


@dataclass(frozen=True)
class EffectiveThumbAxes:
    cmc_abd_zero: float = 0.0
    axial_k: float = 0.0
    mcp_tilt: float = 0.0
    mcp_incl: float = 0.0
    ip_tilt: float = 0.0
    ip_incl: float = 0.0
    mcp_zero: float = 0.0
    ip_zero: float = 0.0
    mcp_abd_tilt: float = 0.0                # used only when the experimental x00 (thumb_mcp_abd) joint is present

    @staticmethod
    def from_legacy(alpha: float, beta: float, gamma: float, k_flex: float = 0.0) -> "EffectiveThumbAxes":
        return EffectiveThumbAxes(cmc_abd_zero=alpha, axial_k=k_flex, mcp_tilt=beta + gamma, ip_tilt=beta + gamma,
                                  mcp_abd_tilt=beta)

    def to_legacy(self, gamma_ref: float, mcp_abd: bool = False) -> dict:
        """One legacy parameter set reproducing these axes. Requires incl = 0, zero offsets = 0 and mcp_tilt == ip_tilt
        (the legacy family). beta - gamma is NOT observable: gamma := gamma_ref fixes the gauge. With mcp_abd (Ec),
        beta = mcp_abd_tilt and gamma_ref is ignored."""
        if abs(self.mcp_incl) > 1e-15 or abs(self.ip_incl) > 1e-15 or abs(self.mcp_tilt - self.ip_tilt) > 1e-15 \
                or abs(self.mcp_zero) > 1e-15 or abs(self.ip_zero) > 1e-15:
            raise ValueError("these effective axes are outside the legacy alpha/beta/gamma family")
        beta = self.mcp_abd_tilt if mcp_abd else self.mcp_tilt - gamma_ref
        return {"alpha": self.cmc_abd_zero, "beta": beta, "gamma": self.mcp_tilt - beta, "k_flex": self.axial_k,
                "gauge": "beta from the x00 axis" if mcp_abd else f"gamma fixed at gamma_ref={gamma_ref}"}

    def canonical(self, ref_tilt: float = math.pi / 2) -> tuple["EffectiveThumbAxes", dict]:
        """Resolve the DISCRETE gauges of each hinge. u = Ry(tilt) Rx(incl) z, and a rotation by q about u equals a
        rotation by -q about -u. Both (tilt + pi, -incl) and (tilt, incl + pi) give -u, so
            (tilt, incl, q) ~ (tilt + pi, -incl, -q) ~ (tilt, incl + pi, -q) ~ (tilt + pi, pi - incl, q).
        Returns the representative with incl in [-pi/2, pi/2] and tilt within +-pi/2 of ref_tilt, and per hinge the sign
        to apply to that joint's angles."""
        w = lambda a: (a + math.pi) % (2 * math.pi) - math.pi
        out, signs = {}, {}
        for j in ("mcp", "ip"):
            t, i, sg = getattr(self, f"{j}_tilt"), w(getattr(self, f"{j}_incl")), 1
            if abs(i) > math.pi / 2:
                i, sg = w(i + math.pi), -sg
            if abs(w(t - ref_tilt)) > math.pi / 2:
                t, i, sg = t + math.pi, -i, -sg
            out[f"{j}_tilt"], out[f"{j}_incl"], signs[j] = ref_tilt + w(t - ref_tilt), w(i), sg
        return replace(self, **out), signs

    def axis(self, joint: str) -> np.ndarray:
        """Hinge axis direction in its parent-bone local frame."""
        t, i = (self.mcp_tilt, self.mcp_incl) if joint == "mcp" else (self.ip_tilt, self.ip_incl)
        return _Ry(t) @ _Rx(i) @ np.array([0.0, 0.0, 1.0])


def _Rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _Ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _fixed(axis, angle):
    return {"axis": axis, "terms": [], "offset": float(angle)}


def _hinge(joint: str, tilt: float, incl: float, zero: float, ktilt_terms: list | None = None) -> list:
    """R_u Rz(q + zero) R_u^T with R_u = Ry(tilt) Rx(incl); optional coupled tilt terms (axial_k * q_cmc_flex)."""
    ry_in = {"axis": "y", "terms": ktilt_terms or [], "offset": float(tilt)}
    ry_out = {"axis": "y", "terms": [{"joint": t["joint"], "coef": -t["coef"]} for t in (ktilt_terms or [])], "offset": -float(tilt)}
    rots = [ry_in]
    if incl:
        rots.append(_fixed("x", incl))
    rots.append({"axis": "z", "terms": [{"joint": joint, "coef": 1.0}], "offset": float(zero)} if zero else {"axis": "z", "joint": joint, "sign": 1})
    if incl:
        rots.append(_fixed("x", -incl))
    rots.append(ry_out)
    return rots


def effective_thumb_links(base_links: list, p: EffectiveThumbAxes, mcp_abd: bool) -> list:
    L = copy.deepcopy(base_links)
    cmc = [{"axis": "z", "joint": "thumb_cmc_flex", "sign": 1}, {"axis": "x", "joint": "thumb_cmc_abd", "sign": 1}]
    if p.cmc_abd_zero:
        cmc.append(_fixed("x", p.cmc_abd_zero))
    L[0]["rotations"] = cmc
    k = [{"joint": "thumb_cmc_flex", "coef": p.axial_k}] if p.axial_k else []
    mcp = _hinge("thumb_mcp_flex", p.mcp_tilt, p.mcp_incl, p.mcp_zero, k)
    if mcp_abd:   # x00 about Ry(mcp_abd_tilt).x, before the MCP hinge (same order as the legacy Ec construction)
        kab = {"axis": "y", "terms": k, "offset": float(p.mcp_abd_tilt)}
        kab_inv = {"axis": "y", "terms": [{"joint": t["joint"], "coef": -t["coef"]} for t in k], "offset": -float(p.mcp_abd_tilt)}
        mcp = [kab, {"axis": "x", "joint": "thumb_mcp_abd", "sign": 1}, kab_inv] + mcp
    L[1]["rotations"] = mcp
    L[2]["rotations"] = _hinge("thumb_ip_flex", p.ip_tilt, p.ip_incl, p.ip_zero, k)
    return L


def build_effective_overlay(vid: str, p: EffectiveThumbAxes, mcp_abd: bool, label: str = "", description: str = "") -> dict:
    from .thumb_variants import MCP_ABD_JOINT
    base = json.loads((ROOT / "spec/hand_model.json").read_text())
    th = next(c for c in base["chains"] if c["name"] == "thumb")
    ov = {"schema": "gesture-os/hand-model-variant@1", "variant_id": vid, "label": label or vid,
          "status": "EXPERIMENTAL (M4 effective-axis parameterisation) - not part of the approved 20-DOF GOS-Hand-1 baseline; not validated anatomy",
          "base_model_version": base["model_version"], "construction": CONSTRUCTION, "description": description,
          "parameters": asdict(p), "gauge_parameters": list(GAUGE_PARAMS),
          "chain_overrides": {"thumb": {"links": effective_thumb_links(th["links"], p, mcp_abd)}}}
    if mcp_abd:
        ov["add_joints"] = [copy.deepcopy(MCP_ABD_JOINT)]
    return ov


def model_for(p: EffectiveThumbAxes, mcp_abd: bool):
    from .kinematics import HandModel
    from .spec import load_spec
    return HandModel(load_spec(variant=build_effective_overlay("EFF", p, mcp_abd)))


# ------------------------------------------------------------------------------------------- identifiability
def landmark_jacobian(param_fn, theta: np.ndarray, poses: list[dict], landmarks=range(1, 5), h: float = 1e-6) -> np.ndarray:
    """Central-difference Jacobian of the stacked thumb landmarks over `poses` wrt geometry parameters theta.
    param_fn(theta) -> HandModel."""
    def stack(th):
        m = param_fn(th)
        base = m.preset("neutral")
        return np.concatenate([m.forward({**base, **q}, "right").landmarks[list(landmarks)].ravel() for q in poses])
    cols = []
    for k in range(len(theta)):
        tp, tm = theta.copy(), theta.copy()
        tp[k] += h; tm[k] -= h
        cols.append((stack(tp) - stack(tm)) / (2 * h))
    return np.array(cols).T


def rank_report(J: np.ndarray, names: list[str], sigma_m: float = 0.001, rel_tol: float = 1e-7) -> dict:
    """Rank, condition number, singular values, null directions and per-parameter standard deviation (landmark noise
    sigma_m, isotropic, independent; geometry-only Jacobian, joints treated as known)."""
    U, s, Vt = np.linalg.svd(J, full_matrices=False)
    tol = s.max() * rel_tol
    rank = int((s > tol).sum())
    null = [dict(zip(names, map(float, Vt[i]))) for i in range(len(s)) if s[i] <= tol]
    inv = np.where(s > tol, 1.0 / np.maximum(s, 1e-300) ** 2, np.inf)
    var = (Vt.T ** 2) @ np.where(np.isfinite(inv), inv, 0.0) * sigma_m ** 2
    nullw = np.sqrt(sum((Vt[i] ** 2) for i in range(len(s)) if s[i] <= tol)) if null else np.zeros(len(names))
    std = np.where(nullw > 1e-3, np.inf, np.sqrt(var))
    return {"n_params": len(names), "rank": rank, "condition_number": float(s.max() / s[rank - 1]) if rank else math.inf,
            "condition_number_full": float(s.max() / s.min()) if s.min() > 0 else math.inf,
            "singular_values": s.tolist(), "null_directions": null,
            "std_at_sigma": dict(zip(names, map(float, std))), "sigma_landmark_m": sigma_m}
