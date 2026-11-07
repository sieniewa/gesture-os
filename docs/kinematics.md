# Gesture OS Hand Lab — kinematic specification (model 0.4.0)

Normative data: `spec/hand_model.json`. Reference code: `python/gesture_os/kinematics.py`.
Port: `web/src/core/kinematics.ts` (parity-tested to 1e-9 m against Python fixtures).
Decision status of every item: `docs/DECISIONS.md`.

> **Validation status.** Segment lengths and base positions are LEGACY v0.2 defaults (uncalibrated, converted to
> the wrist-origin frame by ChatGPT). Anatomical ROM and calibrated thumb CMC axes are UNDECIDED. Tests check internal
> consistency and conventions, not anatomical accuracy.

## Units
Length m · angle rad · time ns (integers). The UI may display mm and degrees.

## Frames
| Frame | Definition |
|---|---|
| forearm | Origin at WRIST (landmark 0). Equal to palm when wrist DOFs are off or zero. |
| palm | Anatomical hand frame. +X radial (toward that hand's thumb), +Y distal (toward middle MCP), +Z palmar. `R_palm = Rz(−wrist_dev) · Rx(wrist_flex)` (PROPOSED). |
| chain link k | Accumulated rotation of links 0..k; origin at the segment's proximal landmark; local +Y along the segment. |
| R (ring) | UNDECIDED. Produced only when a hypothetical `ring_mount {chain, link, offset_fraction}` is passed. |
| world | `p_world = R_root · M_h · p_canonical + t_root`, `M_right = I`, `M_left = diag(−1, 1, 1)`. |
| sensor | Wristband and ring sensor frames are separate and not yet defined. |

**Handedness.** The left hand is an explicit reflection of the canonical right hand. That is an improper transform, not
a rotation. FK reports frame axes as columns (radial, distal, palmar) in world coordinates: `R_root · M_h · R`.
For a left hand this basis is left-handed (det −1) by design. Joint angles are handedness-independent.

## Joints (canonical order = approved legacy IDs)
| idx | id | name | | idx | id | name |
|---|---|---|---|---|---|---|
| 0 | q00 | thumb_cmc_abd | | 4+4k | q04… | {finger}_mcp_flex |
| 1 | q01 | thumb_cmc_flex | | 5+4k | q05… | {finger}_mcp_abd |
| 2 | q02 | thumb_mcp_flex | | 6+4k | q06… | {finger}_pip_flex |
| 3 | q03 | thumb_ip_flex | | 7+4k | q07… | {finger}_dip_flex |
| 20 | w00 | wrist_flex | | 21 | w01 | wrist_dev |

finger k = 0 index, 1 middle, 2 ring, 3 little ("pinky" in identifiers, MediaPipe naming).

## Sign conventions
- Finger flexion > 0: the distal segment rotates toward +Z (palmar).
- Finger abduction > 0: away from the middle finger (index radial, ring/little ulnar, middle radial).
- **Thumb (PROPOSED):** local y = neutral metacarpal direction d (legacy, palm plane), local z = palm normal,
  local x = normalize(d × Z). CMC: `R = R_base · Rz(cmc_flex) · Rx(cmc_abd)`, equivalent to the extrinsic
  `Rz_palm(cmc_flex) · R_(d×Z)(cmc_abd) · R_base`. CMC flexion > 0 moves the metacarpal within the palm plane toward
  the ulnar side; CMC abduction > 0 moves it out of the plane, palmar. MCP and IP flexion > 0 rotate about the carried
  local z (parallel to CMC flexion) toward the ulnar side.
- Wrist flexion > 0 = palmar; radial deviation > 0 = toward the thumb (verified for both hands in tests).

## Forward kinematics, per chain
```
R = R_palm · basis(rest_y, rest_z_hint)     # columns x, y, z; z = Gram–Schmidt(hint); x = y × z
p = R_palm · (s · base_position)            # base landmark (thumb CMC or finger MCP)
for each link k:
    for (axis, joint, sign) in rotations:  R = R · R_axis(sign · q[joint])
    p = p + R · [0, s · length_k, 0]
```
`s` = calibration scale; `calibration.segment_lengths[chain]` overrides link lengths.

## Bounds
- `visualization_bounds`: legacy v0.2 slider limits. Used by UI sliders and preset checks only.
- `anatomical_bounds`: UNDECIDED (null). Never substituted; FK and metrics never clamp.
- Participant-specific bounds: future.

## Validity
A null, NaN or absent joint value is unavailable. That chain stops: the link containing the joint and every distal
landmark become `null`. With wrist DOFs enabled, a missing wrist joint invalidates everything except WRIST.
Per-joint `status` is measured | estimated | unavailable | ambiguous; `uncertainty` is 1σ in rad; frame-level `tracking_valid`.

## Metrics
Defined in `python/gesture_os/metrics.py` (module docstring). Two versioned sets are reported together:
`gos-handlab-legacy-v0` (unchanged) and `gos-bench-1-proposed-v1` (approval pending).
