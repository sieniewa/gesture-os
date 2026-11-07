# M2b summary: where does the remaining pinch failure come from?

Generated data: `web/samples/opposition_study.json` (stage 1 + stage 2), `web/samples/solver_benchmark.json`.
Full tables: `docs/reports/m2b-study.md`, `docs/reports/m2b-solver-benchmark.md`. Definitions: `docs/opposition-spec.md`.

> Exploratory kinematic study. Illustrative radii, provisional/undecided thresholds, legacy uncalibrated geometry, no
> measured reference data. "Passes provisional checks" is not a validated natural pinch.

## 1. Setup in one paragraph
Variants **B** (4-DOF, revised axes; canonical-compatible control) and **E** (5 thumb DOFs + coupled CMC rotation;
leading candidate) were solved with identical budgets (250 samples, 8,000 evaluations), seeds (0–5), contact geometry and
conditions, for thumb–index/middle/ring/little pulp pinch. One factor at a time was varied from the baseline
(R0, visualization bounds, legacy CMC, provisional checks): CMC ±5 mm and ±10 mm per axis, thumb extension bounds,
R1/R2 relaxation, re-optimized curl/tilt limits, tip and lateral pinch. That is 26 conditions and 1,212 independent starts.
Stage 2 re-descended every best solution with a small interior margin in the *objective* only (evaluation unchanged).

## 2. Is the solver able to find valid solutions? (known-reachable benchmark)
| Benchmark | Success per start | Best of 3 starts | Note |
|---|---:|---:|---|
| Landmark IK recovery (RMS < 1 mm) | 100 % (120) | 100 % | median error 0.01–0.02 mm |
| Planted pinch (feasible by construction) | 75 % (120) | 100 % | 111/120 runs hit the evaluation cap |

The engine can recover known poses and find known-feasible pinches with multiple starts. Single starts are unreliable,
so every study case used 6 starts. Optimizer variability is large (worst start up to 5× the best cost, table below).

## 3. Factor effects (mean over the four fingers)
| Condition | Factor | B mean best cost | E mean best cost | B mean mismatch ° | E mean mismatch ° | Polished passes B | Polished passes E |
|---|---|---:|---:|---:|---:|---|---|
| baseline | baseline | 7.47 | 2.59 | 58 | 29 | 0 | 0 |
| cmc_X-5mm | cmc_local | 6.75 | 2.36 | 56 | 32 | 0 | 0 |
| cmc_X+5mm | cmc_local | 7.91 | 2.76 | 61 | 22 | 0 | 0 |
| cmc_Y-5mm | cmc_local | 7.02 | 2.64 | 58 | 25 | 0 | 0 |
| cmc_Y+5mm | cmc_local | 7.88 | 2.42 | 61 | 27 | 0 | 0 |
| cmc_Z-5mm | cmc_local | 8.33 | 3.12 | 66 | 39 | 0 | 0 |
| cmc_Z+5mm | cmc_local | 7.47 | 1.84 | 59 | 21 | 0 | 0 |
| cmc_X-10mm | cmc_stress | 6.05 | 3.94 | 53 | 36 | 0 | 0 |
| cmc_X+10mm | cmc_stress | 8.08 | 3.23 | 60 | 26 | 0 | 0 |
| cmc_Y-10mm | cmc_stress | 6.50 | 2.50 | 52 | 36 | 0 | 0 |
| cmc_Y+10mm | cmc_stress | 8.46 | 4.23 | 62 | 32 | 0 | 0 |
| cmc_Z-10mm | cmc_stress | 8.03 | 3.84 | 65 | 40 | 0 | 0 |
| cmc_Z+10mm | cmc_stress | 7.01 | 1.50 | 51 | 20 | 0 | 0 |
| hyperext_exploration | hyperext | 4.67 | 0.41 | 42 | 11 | 0 | index |
| hyperext_lower-10 | hyperext | 5.93 | 0.78 | 52 | 15 | 0 | 0 |
| hyperext_lower-20 | hyperext | 4.40 | 0.37 | 45 | 9 | 0 | index |
| hyperext_lower-35 | hyperext | 2.84 | 0.09 | 35 | 4 | 0 | middle, ring, pinky |
| relax_R1 | relax | 7.47 | 2.64 | 58 | 30 | 0 | 0 |
| relax_R2 | relax | 7.54 | 2.40 | 59 | 28 | 0 | 0 |
| curl_120 | curl | 15.19 | 9.59 | 87 | 63 | 0 | 0 |
| curl_150 | curl | 9.52 | 3.68 | 70 | 40 | 0 | 0 |
| curl_190 | curl | 6.04 | 2.06 | 50 | 26 | 0 | 0 |
| tilt_25 | tilt | 7.32 | 2.51 | 57 | 29 | 0 | 0 |
| tilt_35 | tilt | 7.32 | 2.51 | 57 | 29 | 0 | 0 |
| type_tip | pinch_type | 7.47 | 5.62 | 69 | 59 | 0 | 0 |
| type_lateral | pinch_type | 4.41 | 5.09 | 54 | 41 | 0 | 0 |

Baseline optimizer variability (cost over 6 independent starts: best / median / worst; terminations)
| Variant | Finger | best | median | worst | step_tolerance / max_evaluations |
|---|---|---:|---:|---:|---|
| B | index | 4.25 | 5.09 | 10.81 | 6 / 0 |
| B | middle | 6.02 | 8.48 | 10.47 | 4 / 2 |
| B | ring | 8.07 | 9.26 | 11.91 | 6 / 0 |
| B | pinky | 11.53 | 15.23 | 23.98 | 6 / 0 |
| E | index | 3.12 | 5.73 | 15.01 | 5 / 1 |
| E | middle | 2.51 | 5.42 | 8.40 | 5 / 1 |
| E | ring | 1.84 | 5.55 | 11.57 | 4 / 2 |
| E | pinky | 2.91 | 10.02 | 10.58 | 1 / 5 |

All starts: 1212; step_tolerance 979, max_evaluations 233.

## 4. Findings
1. **Variant (thumb DOFs and axes) is the largest structural factor.** E has a lower cost than B in all 26 conditions
   (baseline 2.59 vs 7.47; normal mismatch 29° vs 58°). **B never passes**, under any condition or after polishing.
2. **Thumb MCP/IP extension range is the largest single condition effect.** Allowing extension cuts E's cost from 2.59 to
   0.41 (exploration bounds) and 0.09 (−35° lower bound), and its normal mismatch from 29° to 4–11°. All five passing cases
   need thumb hyperextension of about −14° to −29°. Lower bound −10° is not enough for any finger.
3. **CMC base position: small effect, no passes.** ±5 mm changes E's mean cost by −0.75 to +0.53. Palmar displacement (Z+)
   helps most (1.84 at +5 mm, 1.50 at +10 mm); Z− hurts. The legacy CMC position is not the bottleneck.
4. **Non-target relaxation: negligible** (R1 equals baseline within 0.05; R2 within 0.2). Straight companion fingers were
   not what blocked the pinch.
5. **Curl limit is strongly binding; tilt limit is not.** Re-optimizing at 120° or 150° raises costs sharply (E 9.59 / 3.68);
   190° helps only slightly. Tilt 25° and 35° give identical results.
6. **Pinch type:** pulp is easiest. Tip-to-tip and lateral pinch are worse for both variants, as expected, since they need
   different postures and normals.
7. **Solver formulation contributes at the boundaries.** Stage-1 optima sat marginally beyond limits (curl 170.3°, tilt 15.1°,
   margin 4.4 %). Interior-margin polishing turned 5 of these into passes with the evaluation thresholds unchanged. With
   19 % of starts stopping at the evaluation cap and large start-to-start spread, more starts or a constrained solver
   (SQP or augmented Lagrangian) could find further solutions. A failure here is evidence, not proof, of infeasibility.

## 5. Passing cases (stage 2), all variant E with extension allowed
| Condition | Finger | Normal mismatch | Facing | MCP/PIP/DIP | Curl | Tilt | Thumb MCP / IP | Min margin |
|---|---|---:|---:|---|---:|---:|---|---:|
| hyperext_exploration | index | 14° | 15° | 29/83/56 | 168.9° | +14.9° | −10° / −14° | 5.2 % |
| hyperext_lower-20 | index | 6° | 13° | 16/98/53 | 167.8° | +14.4° | −14° / −14° | 5.0 % |
| hyperext_lower-35 | middle | 1° | 1° | 43/109/17 | 168.2° | +10.0° | −28° / −26° | 5.4 % |
| hyperext_lower-35 | ring | 3° | 2° | 43/109/17 | 168.4° | +14.0° | −3° / −28° | 5.5 % |
| hyperext_lower-35 | little | 6° | 3° | 56/97/15 | 168.5° | −14.5° | −27° / −15° | 5.0 % |

All sit close to provisional thresholds (curl ≈ 168°, |tilt| ≈ 14°, margin ≈ 5 %) and use PIP flexion near 100–110°.
They are **geometrically credible candidates under illustrative assumptions**, not validated natural pinches.

## 6. Visual comparison (palm-side view; yellow/cyan arrows = thumb/finger pad normals)
| | B | E |
|---|---|---|
| Thumb–index, baseline (best start) | ![](img/m2b_baseline_B_index.png) | ![](img/m2b_baseline_E_index.png) |
| Thumb–little, baseline (best start) | ![](img/m2b_baseline_B_pinky.png) | ![](img/m2b_baseline_E_pinky.png) |
| Thumb–index, extension −35° (polished) | ![](img/m2b_hyperext_lower-35_B_index.png) | ![](img/m2b_hyperext_lower-35_E_index.png) |
| Thumb–little, extension −35° (polished) | ![](img/m2b_hyperext_lower-35_B_pinky.png) | ![](img/m2b_hyperext_lower-35_E_pinky.png) |

## 7. Answer to the M2b question
- **Model geometry and DOFs (genuine missing degrees of freedom): primary.** The 4-DOF thumb (B), even with revised axes,
  CMC perturbation, extension and relaxation, reaches no passing pinch. Adding MCP abduction plus coupled CMC rotation (E)
  is necessary in this model.
- **Thumb extension range: primary enabling condition.** Legacy 0° lower bounds for thumb MCP/IP block every passing
  solution.
- **Solver performance: secondary, real.** It matters at constraint boundaries and through start-to-start variability.
- **Contact assumptions: secondary.** Pulp contact is the easiest type; the curl limit is binding and its 170° value is
  unvalidated; tilt is not binding; pad radii are illustrative and untested for sensitivity.
- **CMC position and companion fingers: minor.**

## 8. Recommendation
Keep the **4-DOF canonical GOS-Hand-1 baseline unchanged** for compatibility and as the control. Prepare, but do not
adopt, a **candidate anatomical model proposal** based on E: 21 DOFs (+ thumb MCP abduction), coupled CMC axial rotation,
and an explicit thumb MCP/IP extension range. Its adoption should depend on (a) resolving the B/E CMC-axis semantics conflict
(CMC abduction moves the tip mostly proximally in the B/E base geometry, `docs/opposition-spec.md` §7), (b) a constrained
solver and pad-radius sensitivity rerun, and (c) comparison with measured reference pinches (`docs/validation-plan.md`).
