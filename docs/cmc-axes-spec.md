# Thumb CMC axis specification — corrected construction (M3a)

Status: **EXPERIMENTAL** (variants `Bc`, `Ec`). The canonical 20-DOF GOS-Hand-1 thumb (variant A) is unchanged.
Implementation: `python/gesture_os/thumb_variants.py`; files `spec/variants/Bc.json`, `Ec.json` (built by
`python/tools/build_m3a_variants.py`). Tests: `python/tests/test_cmc_semantics.py`. Report: `docs/reports/m3a-fd-sign-report.md`.

## 1. Frames
- **Palm frame P** (anatomical): origin at WRIST, +X radial, +Y distal, +Z palmar (right hand; left hand = reflection).
- **Thumb base frame T0** at the CMC landmark: y0 = d = unit(0.030, 0.021, 0) (legacy neutral metacarpal direction, palm plane),
  z0 = +Z (palm normal), x0 = y0 × z0 = (0.573, −0.819, 0) (in the palm plane, perpendicular to d). R_P←T0 = [x0 y0 z0].
- **Metacarpal frame T1** = frame after the CMC rotations; its y axis is the first-metacarpal direction (landmark 1 → 2).
- **Proximal / distal phalanx frames T2, T3** after the MCP and IP rotations; +y along each segment.

## 2. Rotation sequence (column vectors, post-multiplied in this order)
```
R_T1 = R_T0 · Rz(q_cmc_flex) · Rx(q_cmc_abd) · Rx(α) · Ry(β + k_flex·q_cmc_flex + k_abd·q_cmc_abd)
R_T2 = R_T1 · [Rx(q_mcp_abd)]_(Ec only) · Ry(γ) · Rz(q_mcp_flex) · Ry(−γ)
R_T3 = R_T2 · Ry(γ) · Rz(q_ip_flex) · Ry(−γ)
p2 = p1 + R_T1·(0, L_meta, 0);  p3 = p2 + R_T2·(0, L_prox, 0);  p4 = p3 + R_T3·(0, L_dist, 0)
```
Equivalent extrinsic reading of the first two factors: `Rz_P(q_cmc_flex)` about the palm normal, applied after
`R_(x0')(q_cmc_abd)` about the in-plane axis perpendicular to the metacarpal's projection.

| Parameter | Bc | Ec | Meaning |
|---|---:|---:|---|
| α (neutral elevation) | 40° | 40° | fixed resting elevation; mathematically an abduction offset, rotates no axis |
| β (pronation offset) | 60° | 60° | fixed axial rotation about the metacarpal; moves only the distal chain and pad |
| γ (MCP/IP hinge tilt) | 60° | 60° | hinge axis = Ry(γ)·ẑ, tilted from in-plane toward palmar |
| k_flex, k_abd | 0, 0 | 1.0, 0 | uncalibrated coupling of axial rotation to CMC flexion / abduction |
| thumb_mcp_abd (x00) | — | ±20° (illustrative) | 5th thumb DOF |

Parameter values are the M2 sweep values, deliberately unchanged, so the only difference from M2's B/E is the construction.

## 3. Axis directions and positive signs
| DOF | Axis (palm frame) | Positive motion of the metacarpal (FD-verified) |
|---|---|---|
| q_cmc_flex | +Z (palm normal), at every configuration | parallel to the palm plane, counter-clockwise about +Z = toward the little finger |
| q_cmc_abd | Rz(q_cmc_flex)·x0 (in-plane, ⟂ to the metacarpal projection) | out of the palm plane, palmar; out-of-plane fraction = cos(elevation) |
| axial (β + coupling) | metacarpal long axis (T1 y) | none: rotates the distal chain and thumb pad about the metacarpal |
| q_mcp_flex, q_ip_flex | Ry(γ)·ẑ in the parent frame | flexion of the phalanx (positive toward the pad side); at γ = 0 in-plane toward ulnar |
| q_mcp_abd (Ec) | parent x (before the MCP hinge) | phalanx deviates palmar out of its flexion plane |

## 4. What changed from M2 and why
M2 applied β to the **base frame** (via rest_y/rest_z_hint), which rotated both CMC axes: abduction then moved the tip mostly
proximally, and flexion was in-plane in only ~38–88 % of configurations. M3a applies α and β **after** the CMC rotations, so
both CMC axes stay anchored to the palm. Flexion is 100 % in-plane and 100 % ulnar-directed; abduction is 100 % palmar
(400 samples per variant; `docs/reports/m3a-fd-sign-report.md`).

## 5. Limitations
- Axes are idealised: orthogonal and intersecting at the CMC landmark. The real trapeziometacarpal joint has two oblique,
  non-orthogonal, non-intersecting axes (saddle joint) whose orientation varies across people. Not modelled.
- With a fixed abduction axis, the out-of-plane fraction of abduction falls as cos(elevation): beyond about 45° of total
  elevation the motion increasingly carries the tip back over the palm. Inherent to this approximation.
- The axial coupling rule (k_flex = 1.0) and α, β, γ are uncalibrated M2 sweep values.
- Pad normal orientation depends on β and the coupling (tested: it rotates about the metacarpal axis); no measured pad data.
- The legacy v0.2 construction is preserved separately (`gesture_os/legacy_v02.py`, overlay `L02`) for regression only.
