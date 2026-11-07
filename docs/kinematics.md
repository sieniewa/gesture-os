# Gesture OS Hand Lab — kinematic specification (model 0.3.0)

Normative data: `spec/hand_model.json`. Reference code: `python/gesture_os/kinematics.py`.
Port: `web/src/core/kinematics.ts` (parity-tested to 1e-9 m against Python fixtures).

> **Validation status:** geometry (segment lengths, base positions, thumb axes, joint limits) is a
> plausible adult-hand placeholder. It is **not** derived from GOS-Hand-1 or measured anatomy.
> Tests check internal consistency and conventions, not anatomical accuracy.

## Units
Length m · angle rad · time ns (integers). UI may show mm/deg.

## Frames
| Frame | Definition |
|---|---|
| forearm | Origin at WRIST (landmark 0). Equal to the palm frame when wrist DOFs are off or zero. |
| palm | `R_palm = Rx(wrist_flex) · Rz(-wrist_dev)` relative to forearm. Right hand: +X radial, +Y distal (towards middle MCP), +Z palmar. Right-handed. |
| finger link k | Accumulated rotation of chain links 0..k, origin at the proximal landmark of that segment. Local +Y runs along the segment; local +X is the flexion axis. |
| ring | Index-finger proximal-phalanx frame (`ring_mount`), origin 50 % along the segment. |
| world | `p_world = R_root · M_h · p_forearm + t_root`. `M_right = I`, `M_left = diag(-1,1,1)`. Frame rotations transform as `R_root · M R M` (proper rotations for both hands). |

## Joints (canonical order, index 0–21)
0–3 thumb: `cmc_flex, cmc_abd, mcp_flex, ip_flex`
4–19 index, middle, ring, pinky: `mcp_flex, mcp_abd, pip_flex, dip_flex` each
20–21 optional wrist: `wrist_flex, wrist_dev`

Sign conventions:
- flexion > 0 rotates the distal segment towards +Z (palmar); `R·Rx(+θ)` maps +Y towards +Z.
- finger abduction > 0 moves away from the middle finger (index radial, ring/pinky ulnar, middle radial). Implemented as `Rz(sign·q)` with sign −1 (index, middle) or +1 (ring, pinky).
- thumb CMC abduction > 0 moves the thumb away from the palm plane (palmar/radial); CMC flexion > 0 sweeps it across the palm towards the ulnar side.
- wrist_flex > 0 palmar flexion; wrist_dev > 0 radial deviation.

## Forward kinematics, per chain
```
R = R_palm · basis(rest_y, rest_z_hint)     # columns x,y,z; z = Gram–Schmidt(hint), x = y × z
p = R_palm · (s · base_position)            # base landmark (thumb CMC or finger MCP)
for each link k:
    for each rotation (axis, joint, sign) in order: R = R · R_axis(sign · q[joint])
    p = p + R · [0, s·length_k, 0]           # → link landmark
```
MCP / CMC links apply abduction (about local Z) **then** flexion (about the abducted local X).
`s` = calibration scale; `calibration.segment_lengths[chain]` overrides the link lengths.

## Landmarks
MediaPipe order: 0 WRIST; 1–4 thumb CMC, MCP, IP, TIP; 5–8 index MCP, PIP, DIP, TIP; 9–12 middle; 13–16 ring; 17–20 pinky.
The palm (0, 1, 5, 9, 13, 17) is rigid. Phalanx lengths are constant by construction.

## Validity and uncertainty
- A joint value `null`/NaN/absent = unavailable. FK stops that chain: the link containing the joint and every distal landmark are invalid (`null`). With wrist DOFs enabled, a missing wrist joint invalidates every landmark except WRIST.
- Per-joint `status` ∈ measured | estimated | unavailable | ambiguous; `uncertainty` = 1σ in rad. Frame-level `tracking_valid`.
- Uncertainty is not yet propagated to landmarks.

## Metrics (also `python/gesture_os/metrics.py`)
- Joint-angle MAE: mean |Δq| over joints valid in both streams (wrist joints only if both streams model them).
- MPJPE: mean landmark distance after translating both poses so WRIST is at the origin. No rotation or scale alignment.
- Fingertip error: MPJPE over landmarks 4, 8, 12, 16, 20.
- Sequence aggregates pool every valid (frame, entry) pair. Frames with `tracking_valid=false` in either stream are excluded and counted.

## Validated properties (automated tests)
Segment-length invariance (random poses, both hands, wrist on) · straight collinear fingers at zero pose ·
flexion direction per finger/joint · PIP/DIP planarity · abduction direction per finger · left = exact X-mirror,
proper rotation frames · chirality · wrist transform = rigid rotation about WRIST with expected matrix ·
missing-data propagation · ring frame placement · root transform · thumb tip can reach each fingertip
within 10 mm (reachability only) · Pinch preset contact < 10 mm.
