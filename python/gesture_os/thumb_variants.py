"""Axis-corrected experimental thumb variants (M3a). Builds overlay dicts for spec/variants/.

Corrected construction (local frames; column vectors; rotations post-multiplied in the listed order):

  base frame T0 (unchanged canonical): y0 = d (legacy neutral metacarpal direction, palm plane), z0 = palm normal +Z,
                                      x0 = y0 x z0 (in-plane, perpendicular to d)
  CMC link:  R_cmc = T0 . Rz(q_cmc_flex) . Rx(q_cmc_abd) . Rx(alpha) . Ry(beta + k_flex*q_cmc_flex + k_abd*q_cmc_abd)
             - flexion rotates the metacarpal about the PALM NORMAL -> motion stays parallel to the palm plane, toward the
               ulnar side for q > 0 (at any abduction/elevation);
             - abduction rotates it about the in-plane axis Rz(flex).x0, perpendicular to the metacarpal's in-plane
               projection -> motion leaves the palm plane, palmar for q > 0 (primarily out-of-plane while the total
               elevation q_abd + alpha stays below 45 deg; beyond that the same rotation increasingly moves the tip back
               over the palm, a geometric property of a fixed abduction axis);
             - alpha: fixed resting elevation (equivalent to an abduction offset; does NOT rotate any axis);
             - Ry(...): axial rotation about the metacarpal's own long axis (fixed pronation offset beta plus the optional
               uncalibrated coupling). It never moves the metacarpal, only the distal chain and the pad orientation.
  MCP link (E only): Rx(q_mcp_abd) first, then the MCP hinge.
  MCP / IP hinge: Ry(gamma) . Rz(q) . Ry(-gamma)  = rotation about Ry(gamma).z (tilt from the in-plane hinge toward palmar).

In the M2 construction the pronation offset was applied to the BASE frame, which rotated both CMC axes: CMC abduction then
moved the tip mostly proximally. That construction is kept unchanged in spec/variants/B.json and E.json for the record.
Axes are idealised and intersecting; real CMC axes are oblique, non-orthogonal and non-intersecting (not modelled).
"""
from __future__ import annotations
import copy
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

MCP_ABD_JOINT = {"name": "thumb_mcp_abd", "legacy_id": "x00", "group": "thumb", "optional": False, "experimental": True,
                 "visualization_bounds": [math.radians(-20), math.radians(20)], "anatomical_bounds": None,
                 "note": "EXPERIMENTAL 5th thumb DOF: palmar deviation of the proximal phalanx out of the thumb flexion plane. "
                         "Bounds illustrative, not anatomical ROM."}


def _fixed(axis, angle):
    return {"axis": axis, "terms": [], "offset": float(angle)}


def corrected_thumb_links(base_links: list, alpha: float, beta: float, gamma: float, mcp_abd: bool,
                          k_flex: float = 0.0, k_abd: float = 0.0) -> list:
    L = copy.deepcopy(base_links)
    cmc = [{"axis": "z", "joint": "thumb_cmc_flex", "sign": 1}, {"axis": "x", "joint": "thumb_cmc_abd", "sign": 1}]
    if alpha:
        cmc.append(_fixed("x", alpha))
    terms = [t for t in ({"joint": "thumb_cmc_flex", "coef": k_flex}, {"joint": "thumb_cmc_abd", "coef": k_abd}) if t["coef"]]
    if beta or terms:
        cmc.append({"axis": "y", "terms": terms, "offset": float(beta)})
    L[0]["rotations"] = cmc
    for k, j in ((1, "thumb_mcp_flex"), (2, "thumb_ip_flex")):
        rots = [{"axis": "z", "joint": j, "sign": 1}]
        if gamma:
            rots = [_fixed("y", gamma)] + rots + [_fixed("y", -gamma)]
        if k == 1 and mcp_abd:
            rots = [{"axis": "x", "joint": "thumb_mcp_abd", "sign": 1}] + rots
        L[k]["rotations"] = rots
    return L


def build_overlay(vid: str, alpha: float, beta: float, gamma: float, mcp_abd: bool, k_flex: float = 0.0, k_abd: float = 0.0,
                  label: str = "", description: str = "") -> dict:
    base = json.loads((ROOT / "spec/hand_model.json").read_text())
    th = next(c for c in base["chains"] if c["name"] == "thumb")
    ov = {"schema": "gesture-os/hand-model-variant@1", "variant_id": vid, "label": label or vid,
          "status": "EXPERIMENTAL (M3a, axis-corrected construction) - not part of the approved 20-DOF GOS-Hand-1 baseline; not validated anatomy",
          "base_model_version": base["model_version"], "construction": "m3a-corrected-cmc-v1",
          "description": description,
          "parameters": {"neutral_elevation_rad": alpha, "pronation_offset_rad": beta, "mcp_ip_hinge_tilt_rad": gamma,
                         "k_flex": k_flex, "k_abd": k_abd},
          "chain_overrides": {"thumb": {"links": corrected_thumb_links(th["links"], alpha, beta, gamma, mcp_abd, k_flex, k_abd)}}}
    if mcp_abd:
        ov["add_joints"] = [copy.deepcopy(MCP_ABD_JOINT)]
    return ov
