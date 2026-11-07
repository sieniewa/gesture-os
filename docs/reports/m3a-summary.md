# M3a summary: do corrected thumb axes and constrained optimization resolve the pinch failure?

**Answer: No.** With the CMC axes corrected and a constrained solver that demonstrably solves reachable problems and rejects
unreachable ones, **no pulp pinch passes without thumb extension** for either variant. Every passing solution keeps several
joints on the edge of the allowed range (thumb MCP/IP at the extension limit, CMC flexion at its upper limit, target-finger joints
at bounds). Ec's passing contacts lie over the palm, proximal to the knuckle row. The remaining limitation is the **model geometry
and its uncalibrated parameters**, not the solver and not the contact thresholds varied here.

> Exploratory kinematic study: legacy uncalibrated geometry, illustrative radii, provisional per-type thresholds, idealised
> CMC axes. "Passes" is not a validated natural pinch.

Sources: `docs/reports/m3a-study.md` (all 16 conditions, per-check violations), `m3a-solver-comparison.md`,
`m3a-fd-sign-report.md`, `docs/cmc-axes-spec.md`, `legacy/README.md`.

## 1. Corrected CMC axes (outputs 1–2)
Bc/Ec: CMC flexion is 100 % in-plane and 100 % ulnar-directed; abduction is 100 % palmar (median out-of-plane fraction 0.96),
400 FD samples per variant, both hands. The M2 B/E construction is kept for the record: flexion in-plane fraction min 0.38,
ulnar-directed in only 76–79 % of samples. Spec: `docs/cmc-axes-spec.md`.

## 2. Solver evidence (outputs 3–4)
| Benchmark (identical 8000-evaluation budgets, seeds 0–2) | Heuristic | Constrained (SLSQP two-phase) |
|---|---:|---:|
| Planted reachable pinches, success per start | 0/72 | **45/72** |
| Planted reachable pinches, success best of 3 starts | 0/24 | **21/24** |
| U1 unreachable (−40 mm overlap), any success | none | none (min error 24.5 mm) |
| U2 unreachable (+400 mm), any success | none | none (min error ~200 mm) |
| Median evaluations per start (planted) | 5298 | 365 |

The constrained solver is the more capable engine and never reports success on impossible targets. It still misses 3 of 24
planted cases in 3 starts, so the study used 6 starts. A study failure is therefore strong evidence, but not proof, of
infeasibility under the stated assumptions.

## 3. Sensitivity (output 5): passing starts out of 6, pulp pinch unless noted
| Condition | Bc index | Bc middle | Bc ring | Bc little | Ec index | Ec middle | Ec ring | Ec little |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| ext_modest_a | 0/6 | 0/6 | 0/6 | 0/6 | 1/6 | 0/6 | 0/6 | 0/6 |
| ext_modest_b | 0/6 | 1/6 | 0/6 | 0/6 | 3/6 | 0/6 | 0/6 | 0/6 |
| ext_stress | 3/6 | 1/6 | 0/6 | 0/6 | 4/6 | 4/6 | 4/6 | 0/6 |
| cmc_X-5mm | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| cmc_X+5mm | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| cmc_Y-5mm | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| cmc_Y+5mm | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| cmc_Z-5mm | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| cmc_Z+5mm | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| pad_x0.8 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| pad_x1.2 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| curl_150 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| curl_190 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| type_tip | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 5/6 | 3/6 | 6/6 |
| type_lateral | 0/6 | — | — | — | 0/6 | — | — | — |
| heuristic at baseline | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |

**Factor effects**
- **Thumb extension: the only factor that produces pulp passes.** Control 0 → modest (−10/−10°) Ec index 1/6 → modest (−15/−20°)
  Ec index 3/6 and Bc middle 1/6 → stress (−30°) Ec index/middle/ring 4/6, Bc index 3/6. Every passing solution uses the full
  extension the condition allows (thumb MCP/IP sit on the margin edge of the bound), so **all pulp passes are extension-dependent
  and flagged**.
- **CMC position ±5 mm, pad radius ×0.8/×1.2, curl limit 150°/190°: no effect.** Ec fails the same three checks (contact,
  normal mismatch, facing) in every one of these conditions. The binding problem is contact-normal orientation.
- **Pinch type:** tip-to-tip gives Ec passes without extension (middle 5/6, ring 3/6, little 6/6), but with thumb IP flexion at
  its upper limit and normal mismatch of 38–45° against a provisional 45° tip threshold. These are boundary passes. Lateral
  pinch fails for both (Ec normal mismatch 83°).
- **Variant:** Ec reaches better orientation than Bc at baseline (index 47° vs 45°, but Bc also violates curl, tilt and
  collision); Bc passes only with extension.

## 4. Why every case fails, or how close it is (output 7)
Control condition, best start (violations beyond thresholds; full table for every condition in `m3a-study.md`):
| Variant | Finger | Contact | Normal mismatch | Facing | Curl | Tilt | Penetration | Thumb MCP/IP |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Ec | index | +0.1 mm | +17.5° | +5.8° | — | — | — | 5°/5° (lowest allowed) |
| Ec | middle | +1.5 mm | +43.0° | +26.9° | — | — | — | 6°/5° |
| Ec | ring | +1.5 mm | +54.2° | +24.5° | — | — | — | 26°/5° |
| Ec | little | +1.9 mm | +72.5° | +23.1° | — | — | — | 54°/5° |
| Bc | index | 0.0 mm | +15.5° | +0.4° | +4.5° | +3.6° | +0.2 mm | 5°/5° |
| Bc | middle | +0.9 mm | +13.5° | +31.8° | +13.6° | +0.6° | +0.5 mm | 5°/5° |
Pattern: the thumb IP is always driven to the lowest value it is allowed (the solver wants extension), and the thumb pad
cannot be turned to face the finger pad. Mismatch grows from index to little.

## 5. All passing cases, with boundary dependence
| Condition | Variant | Finger | Passing starts | Contact point (palm frame, mm) y distal · z palmar | Thumb MCP/IP ° (margin-edge?) | Target MCP/PIP/DIP ° | Mismatch / threshold | Joints at margin edge |
|---|---|---|---:|---|---|---|---|---|
| ext_modest_a | Ec | index | 1/6 | 73 · 73 | -5/-5 | 76/48/5 | 30° / 30° | t.cmc↑, t.mcp↓, t.ip↓, index_mcp_abd↓, index_dip↓, t.mcp_abd↓ |
| ext_modest_b | Bc | middle | 1/6 | 107 · 38 | -10/-14 | 26/109/34 | 23° / 30° | t.cmc↑, t.mcp↓, t.ip↓, middle_pip↑ |
| ext_modest_b | Ec | index | 3/6 | 66 · 73 | -10/-14 | 87/38/5 | 16° / 30° | t.cmc↑, t.mcp↓, t.ip↓, index_mcp_abd↓, index_dip↓, t.mcp_abd↓ |
| ext_stress | Bc | index | 3/6 | 111 · 28 | -24/-24 | 5/103/46 | 14° / 30° | t.mcp↓, t.ip↓, index_mcp↓ |
| ext_stress | Bc | middle | 1/6 | 99 · 44 | -24/-24 | 37/109/15 | 11° / 30° | t.cmc↑, t.mcp↓, t.ip↓, middle_pip↑ |
| ext_stress | Ec | index | 4/6 | 57 · 72 | -24/-24 | 100/24/10 | 7° / 30° | t.cmc↑, t.mcp↓, t.ip↓, index_mcp↑, index_mcp_abd↓ |
| ext_stress | Ec | middle | 4/6 | 58 · 69 | -24/-24 | 90/54/5 | 15° / 30° | t.cmc↑, t.mcp↓, t.ip↓, middle_dip↓, t.mcp_abd↓ |
| ext_stress | Ec | ring | 4/6 | 54 · 68 | -24/-24 | 100/30/25 | 29° / 30° | t.cmc↑, t.mcp↓, t.ip↓, ring_mcp↑, t.mcp_abd↓ |
| type_tip | Ec | middle | 5/6 | 119 · 44 | 5/5 | 12/78/80 | 42° / 45° | t.cmc↑, t.mcp↓, t.ip↓ |
| type_tip | Ec | ring | 3/6 | 43 · 58 | 19/90 | 97/68/5 | 45° / 45° | t.cmc↓, t.ip↑, ring_mcp_abd↑, ring_dip↓, t.mcp_abd↑ |
| type_tip | Ec | pinky | 6/6 | 43 · 53 | 11/90 | 100/58/5 | 38° / 45° | t.cmc↓, t.ip↑, pinky_mcp↑, pinky_mcp_abd↑, pinky_dip↓, t.mcp_abd↑ |

Every pass has at least three joints within 1° of the margin edge of their bound ("↓" lower, "↑" upper). **Ec contact points lie
43–73 mm from the wrist, proximal to the MCP row (81–97 mm), i.e. over the palm.** Bc's lie 99–111 mm, distal to the MCP row.
The current checks do not constrain contact location; this is a missing plausibility criterion (question for ChatGPT).

## 6. Images (output 6), palm-side view; yellow/cyan arrows = thumb/finger contact normals
| | Bc | Ec |
|---|---|---|
| Pulp–index, control (fails) | ![](img/m3a_baseline_Bc_index.png) | ![](img/m3a_baseline_Ec_index.png) |
| Pulp–middle, control (fails) | ![](img/m3a_baseline_Bc_middle.png) | ![](img/m3a_baseline_Ec_middle.png) |
| Pulp–middle, modest extension −15/−20° | ![](img/m3a_ext_modest_b_Bc_middle.png) (passes, PIP at bound) | ![](img/m3a_ext_modest_b_Ec_middle.png) (fails) |
| Pulp–index, modest ext. (Ec passes, contact over the palm) | — | ![](img/m3a_ext_modest_b_Ec_index.png) |
| Pulp–middle, stress −30° (Ec passes) | — | ![](img/m3a_ext_stress_Ec_middle.png) |
| Tip–index (fails) | ![](img/m3a_type_tip_Bc_index.png) | ![](img/m3a_type_tip_Ec_index.png) |
| Tip–little (Ec passes, IP at upper limit) | — | ![](img/m3a_type_tip_Ec_pinky.png) |
| Lateral (key) pinch, index (fails) | ![](img/m3a_type_lateral_Bc_index.png) | ![](img/m3a_type_lateral_Ec_index.png) |

## 7. Legacy regression (output 8)
123 tests pass: the reimplementation matches the archived v0.2 code to < 1e-12 m; the current canonical model reproduces the
legacy long fingers, wrist and thumb CMC/MCP exactly; overlay L02 reproduces v0.2 completely. Findings: legacy thumb q00/q01
meanings are swapped relative to the current definitions; legacy wrist deviation sign is handedness-dependent.

## 8. Conclusion and recommendation
1. Correcting the CMC axes fixed the joint semantics (a prerequisite) but **did not make pulp pinch feasible without extension**.
2. The constrained solver removes the "solver failure" explanation for the control condition: it solves planted problems
   (88 % best of 3) and still finds no feasible pulp pinch without extension for either variant, in all 6 starts.
3. The remaining causes are in the **model**: legacy thumb geometry (uncalibrated lengths, CMC position and resting
   orientation), idealised intersecting CMC axes and the uncalibrated M2 parameters (α, β, γ, coupling).
   Varying single factors within ±5 mm or ±20 % does not fix it.
4. **Keep the canonical 20-DOF model. Do not promote Ec.** Ec meets the semantics criterion but fails "no dependence on extreme
   extension" and "plausible configurations" (all passes at bounds; contacts over the palm).
5. **Next:** stop optimising the uncalibrated geometry. Fit Bc/Ec (and A) by IK to **independently measured** pinch poses with
   participant-specific geometry (`docs/validation-plan.md` §4b). Add a contact-location measure. Re-derive α, β, γ, coupling
   and the CMC position from data rather than from sweeps.
