# M2 report — RUN 1 (rubric revision 1, superseded by run 2; kept for the record)

> Kinematic study of illustrative models with legacy uncalibrated geometry and provisional rubric. Not anatomical validation; not acceptance criteria.

Model 0.4.1 · legacy segment lengths for every variant · non-target fingers neutral · wrist off · solver budget (700, 4) × seeds [0, 1, 2]

## Provisional rubric (Claude's proposal for review, not acceptance criteria)
- pad contact: |pad gap| ≤ 2 mm (pad centres at 60% of the distal segment, illustrative pad radii)
- pads opposed: angle(n_thumb, −n_finger) ≤ 30°; pads facing each other's centre ≤ 30°
- no hook: DIP − PIP ≤ 10° and MCP+PIP+DIP ≤ 170°
- no self-intersection: capsule penetration ≤ 1 mm; within limits: every used joint ≥ 5% of its range from a visualization bound

## Variants
| | Model | Parameters |
|---|---|---|
| A | 4-DOF M1 baseline | — |
| B | 4-DOF, revised axes and neutral orientation | neutral_elevation = 40°, pronation_offset = 60°, mcp_ip_hinge_tilt = 60° |
| C | 5-DOF, + thumb MCP abduction | — |
| D | 5-DOF + coupled CMC axial rotation | k_flex = 1.0, k_abd = 0.0 |
| E | Exploratory: B geometry + C + D | neutral_elevation = 40°, pronation_offset = 60°, mcp_ip_hinge_tilt = 60°, k_flex = 1.0, k_abd = 0.0 |

## Results (best solution per variant and finger)

| Variant | Finger | Natural (prov.) | Pad gap mm | Tip sep. mm | Pad opposition ° | Facing ° | MCP/PIP/DIP ° | Penetration mm | Min limit margin | Sensitivity mm/° | Failing checks |
|---|---|---|---:|---:|---:|---:|---|---:|---|---:|---|
| A | index | no | 0.3 | 12.6 | 52 | 29 | 86/32/0 | 0.0 | 0% (thumb_cmc_abd) | 0.83 | pads_opposed, within_limit_margin |
| A | middle | no | 0.6 | 14.0 | 70 | 39 | 94/33/13 | 0.0 | 0% (thumb_cmc_abd) | 0.88 | pads_opposed, pads_facing, within_limit_margin |
| A | ring | no | 0.6 | 12.4 | 91 | 45 | 70/70/0 | 0.0 | 0% (thumb_cmc_flex) | 0.82 | pads_opposed, pads_facing, within_limit_margin |
| A | pinky | no | 1.3 | 21.8 | 102 | 74 | 98/89/3 | 1.4 | 4% (pinky_mcp_abd) | 0.65 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| B | index | no | 0.8 | 19.8 | 39 | 40 | 32/81/61 | 1.2 | 4% (thumb_mcp_flex) | 0.79 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| B | middle | no | 0.9 | 18.4 | 53 | 42 | 50/90/35 | 1.2 | 4% (thumb_ip_flex) | 0.83 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| B | ring | no | 1.2 | 15.7 | 59 | 47 | 41/96/35 | 1.2 | 3% (thumb_ip_flex) | 0.80 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| B | pinky | no | 1.3 | 12.7 | 74 | 57 | 63/51/57 | 1.4 | 2% (thumb_ip_flex) | 0.81 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| C | index | no | 0.2 | 11.8 | 33 | 17 | 105/8/0 | 0.0 | 0% (thumb_cmc_abd) | 0.83 | pads_opposed, within_limit_margin |
| C | middle | no | 0.3 | 11.8 | 75 | 37 | 77/62/0 | 0.0 | 0% (thumb_ip_flex) | 0.83 | pads_opposed, pads_facing, within_limit_margin |
| C | ring | no | 0.7 | 12.9 | 89 | 44 | 79/57/3 | 0.0 | 0% (thumb_cmc_flex) | 0.82 | pads_opposed, pads_facing, within_limit_margin |
| C | pinky | no | 1.1 | 22.3 | 87 | 57 | 94/95/2 | 1.2 | 2% (pinky_dip_flex) | 0.62 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| D | index | no | 0.5 | 19.2 | 49 | 33 | 54/56/64 | 1.1 | 3% (thumb_ip_flex) | 0.79 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| D | middle | no | 0.5 | 21.5 | 47 | 24 | 64/86/28 | 1.1 | 1% (thumb_cmc_flex) | 0.82 | pads_opposed, no_hook, no_self_intersection, within_limit_margin |
| D | ring | no | 1.4 | 17.5 | 48 | 55 | 43/101/29 | 1.4 | 3% (thumb_cmc_flex) | 0.78 | pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| D | pinky | no | 3.9 | 19.4 | 76 | 86 | 91/34/46 | 1.1 | 0% (thumb_cmc_flex) | 0.70 | pad_contact, pads_opposed, pads_facing, no_hook, no_self_intersection, within_limit_margin |
| E | index | no | 0.4 | 20.3 | 32 | 24 | 35/76/62 | 1.1 | 3% (thumb_mcp_abd) | 0.81 | pads_opposed, no_hook, no_self_intersection, within_limit_margin |
| E | middle | no | 0.1 | 21.0 | 23 | 12 | 42/105/25 | 0.4 | 0% (thumb_mcp_flex) | 0.81 | no_hook, within_limit_margin |
| E | ring | no | 0.0 | 19.6 | 23 | 12 | 48/110/13 | 0.8 | 4% (thumb_mcp_abd) | 0.78 | no_hook, within_limit_margin |
| E | pinky | no | 0.2 | 15.4 | 14 | 34 | 38/91/41 | 1.1 | 0% (thumb_cmc_flex) | 0.75 | pads_facing, no_hook, no_self_intersection, within_limit_margin |

Reference: the M1 **Pinch preset** (variant A, index) scores pad gap 1.1 mm, pad opposition 146°, facing 100°, failing: pads_opposed, pads_facing, no_hook, within_limit_margin.

## Natural-pinch count per variant
| Variant | Fingers passing all provisional checks |
|---|---|
| A | 0/4  |
| B | 0/4  |
| C | 0/4  |
| D | 0/4  |
| E | 0/4  |

## Sweeps
Best B: elevation 40°, pronation offset 60°, hinge tilt 60° (objective sum 32.09).
Best D: k_flex 1.0, k_abd 0.0 (objective sum 43.60).

| B elevation ° | pronation ° | hinge tilt ° | objective sum |
|---:|---:|---:|---:|
| 40 | 60 | 60 | 32.09 |
| 20 | 60 | 60 | 33.82 |
| 20 | 30 | 60 | 34.11 |
| 20 | 60 | 30 | 42.24 |
| 40 | -30 | 0 | 42.77 |
| 40 | 30 | 60 | 43.77 |
| 40 | 60 | 30 | 45.34 |
| 0 | 60 | 30 | 46.18 |
| 0 | 60 | 0 | 50.40 |
| 0 | 0 | 60 | 51.65 |
| 0 | 30 | 60 | 52.80 |
| 20 | 60 | 0 | 54.84 |
| 0 | -30 | 30 | 55.64 |
| 40 | 60 | 0 | 56.26 |
| 20 | -30 | 0 | 57.31 |
| 40 | 0 | 60 | 58.51 |
| 0 | 30 | 30 | 59.05 |
| 0 | 0 | 0 | 61.48 |
| 0 | -30 | 60 | 62.60 |
| 40 | -30 | 60 | 63.96 |
| 20 | 30 | 30 | 64.40 |
| 20 | -30 | 30 | 66.13 |
| 40 | 30 | 30 | 66.32 |
| 0 | -30 | 0 | 67.94 |
| 0 | 0 | 30 | 68.60 |
| 20 | 0 | 60 | 68.90 |
| 0 | 30 | 0 | 69.17 |
| 40 | 0 | 30 | 69.78 |
| 20 | 30 | 0 | 72.38 |
| 0 | 60 | 60 | 72.46 |
| 20 | -30 | 60 | 73.45 |
| 20 | 0 | 30 | 77.53 |
| 20 | 0 | 0 | 78.69 |
| 40 | 0 | 0 | 80.41 |
| 40 | 30 | 0 | 80.83 |
| 40 | -30 | 30 | 84.54 |

| D k_flex | k_abd | objective sum |
|---:|---:|---:|
| 1.0 | 0.0 | 43.60 |
| 0.75 | 0.5 | 46.04 |
| 0.5 | -0.5 | 51.32 |
| 0.5 | 0.5 | 51.57 |
| 0.25 | 0.0 | 56.38 |
| 0.25 | 0.5 | 60.12 |
| -0.5 | 0.0 | 60.46 |
| 1.0 | 0.5 | 60.69 |
| 0.0 | 0.0 | 62.21 |
| 0.0 | 0.5 | 62.68 |
| 1.0 | -0.5 | 62.72 |
| 0.75 | 0.0 | 63.29 |
| 0.5 | 0.0 | 65.24 |
| 0.25 | -0.5 | 65.97 |
| -0.5 | 0.5 | 67.72 |
| 0.75 | -0.5 | 68.76 |
| 0.0 | -0.5 | 75.47 |
| -0.5 | -0.5 | 96.76 |

## Interpretation
See the M2 handoff (`docs/handoffs/`) for the written interpretation of these generated numbers.
