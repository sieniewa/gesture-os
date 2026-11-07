# M1 report: thumb axes and opposition reachability (model 0.4.0)

**Scope.** Geometric reachability of the provisional 4-DOF thumb with LEGACY v0.2 geometry, within LEGACY
visualization bounds. This is not an anatomical validation: there is no collision model, no soft tissue, no
contact pads, and the bounds are not anatomical ROM.

## Setup
- Thumb CMC at (0.033, 0.035, 0.003) m, neutral metacarpal direction d = normalize(0.030, 0.021, 0) (palm plane).
- Segment lengths 0.036 / 0.027 / 0.026 m (total 0.089 m).
- CMC axes per ChatGPT's recommendation: flexion about palm normal +Z, abduction about normalize(d × Z).
- Search: random sampling plus coordinate descent over thumb (4 joints), with or without the target finger's
  MCP/PIP/DIP flexion free, all clamped to visualization bounds. Distances are thumb tip (4) to fingertip.

## Results (minimum achievable tip-to-tip distance, mm)

| Thumb MCP/IP flexion axis | Target finger | index | middle | ring | little |
|---|---|---:|---:|---:|---:|
| local x (palmar), as in v0.3 | fixed 55/50/20° | 10.5 | 25.8 | 29.4 | 41.9 |
| local z (parallel to CMC flexion) | fixed 55/50/20° | 11.5 | 25.8 | 25.2 | 21.5 |
| local x + fixed −45° twist | fixed | 11.4 | 25.8 | 26.1 | 23.6 |
| local x (palmar) | **free** | 0.0 | 0.0 | 16.3 | 18.3 |
| **local z (adopted)** | **free** | **0.0** | **0.0** | **0.0** | **0.0** |
| local x + fixed −45° twist | free | 0.0 | 0.0 | 0.0 | 6.8 |

With the target finger fixed, the middle-finger result (25.8 mm) does not change with axis choice. That is a
length limit: the fixed-posture middle fingertip is about 124 mm from the CMC, the thumb is 89 mm long.

## Decision taken (PROPOSED, needs approval)
Thumb MCP and IP flexion rotate about the thumb's carried local z axis, parallel to the CMC flexion axis, so
all thumb flexion happens in one plane. This matches the anatomical description that thumb flexion moves
across the palm, and it is the only tested variant that reaches all four fingertips. No CMC axial rotation was
added (not authorised); a fixed twist offset was tested and rejected as unnecessary.

## Pinch preset
Solved jointly over thumb + index for tip coincidence: d(4, 8) < 0.001 mm. **The posture is not natural:** the
index tip hooks back proximal of its DIP joint (tip y = 78 mm, DIP y = 98 mm) and thumb CMC abduction is 63°,
near the 65° visualization bound. Penalising the hook produced a fist-like index (MCP 105°, PIP 110°) with the
thumb at its MCP/IP limits, which is worse. Conclusion: legacy thumb geometry (short, CMC far proximal) plus
4 DOFs gives no natural tip-to-tip pinch. Possible causes for ChatGPT to assess: thumb length/CMC position
(legacy defaults are uncalibrated), the missing CMC pronation coupling, the missing thumb MCP abduction.

## Automated checks (python/tests/test_thumb_opposition.py, test_kinematics.py)
- The thumb tip can meet each fingertip within 2 mm (target finger free).
- Pinch preset contact < 2 mm.
- CMC flexion keeps the thumb in the palm plane and moves it ulnar; CMC abduction moves it palmar about d × Z.
- MCP/IP flexion stays in the CMC flexion plane.
