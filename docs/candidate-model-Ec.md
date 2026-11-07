# Candidate model specification: GOS-Hand-1-candidate-Ec (EXPERIMENTAL)

> **EXPERIMENTAL. NOT PROMOTED. NOT VALIDATED ANATOMY.** The canonical GOS-Hand-1 model remains the approved 20-DOF baseline
> (variant A, `spec/hand_model.json`). This document specifies the leading experimental candidate so that it can be reviewed
> and later evaluated against independent reference measurements. No request for promotion is made.

## 1. Identity
| Field | Value |
|---|---|
| Variant id | `Ec` (`spec/variants/Ec.json`) |
| Construction | `m3a-corrected-cmc-v1` (`docs/cmc-axes-spec.md`) |
| Base model | `gos-handlab-kinematic` 0.5.0 (geometry: legacy v0.2, uncalibrated) |
| Independent DOFs | 21 = canonical 20 (q00–q19) + `thumb_mcp_abd` (x00); wrist w00–w01 optional as canonical |
| Coupled (dependent) motion | CMC axial rotation = β + k_flex·q_cmc_flex + k_abd·q_cmc_abd (β = 60°, k_flex = 1.0, k_abd = 0; uncalibrated) |
| Fixed geometry parameters | α = 40° resting elevation, γ = 60° MCP/IP hinge tilt (M2 sweep values) |

## 2. Kinematics
Long fingers, wrist, landmark indexing, frames and units are identical to the canonical model (stored MCP abduction =
legacy signed rotation, + = ulnar). Thumb chain per `docs/cmc-axes-spec.md` §2:
```
R_T1 = R_T0 · Rz(q01_cmc_flex) · Rx(q00_cmc_abd) · Rx(α) · Ry(β + k_flex·q01_cmc_flex)
R_T2 = R_T1 · Rx(x00_mcp_abd) · Ry(γ) · Rz(q02_mcp_flex) · Ry(−γ)
R_T3 = R_T2 · Ry(γ) · Rz(q03_ip_flex) · Ry(−γ)
```
Semantics (finite-difference verified, both hands): CMC flexion moves the first metacarpal parallel to the palm toward the
little finger; CMC abduction moves it palmar, out of the palm plane; the coupling turns the pad about the metacarpal without
moving it.

## 3. Ranges used in research (not anatomical)
Visualization bounds as canonical; `thumb_mcp_abd` ±20°. Thumb MCP/IP extension is used only in labelled experimental
categories (modest: MCP −10/−15°, IP −10/−20°; stress: −30°). Nothing below −30° is authorised.

## 4. Status against the promotion criteria (M3a directive §9)
| Criterion | Status after M3a | Evidence |
|---|---|---|
| Correct joint-motion semantics | **Met for CMC flex/abd** (idealised axes) | `docs/reports/m3a-fd-sign-report.md` |
| Consistently solves known-reachable cases | **Partly**: constrained solver 88 % best-of-3, 63 % per start on planted pinches | `docs/reports/m3a-solver-comparison.md` |
| Plausible finger and thumb configurations | **Not met**: every pass has ≥ 3 joints at the edge of their range; pulp contacts lie over the palm (43–73 mm from the wrist, proximal to the MCP row) | `docs/reports/m3a-summary.md` §5 |
| No dependence on extreme extension in representative poses | **Not met**: no pulp pass without extension; all pulp passes use the full extension allowed | `docs/reports/m3a-summary.md` §3 |
| Passes collision and joint-limit checks under documented assumptions | **Only at bounds** (illustrative capsule model, 5 % margin) | `docs/reports/m3a-study.md` |
| Left/right geometry preserved | **Met** (explicit reflection; pinch metrics mirror-invariant; tests) | `python/tests/` |
| Evaluated against independent reference measurements | **Not started** (no data) | `docs/validation-plan.md` |

## 4b. M3b additions (still EXPERIMENTAL; no promotion requested)
- **Identifiability (synthetic, R0):** from 21 landmarks, β and γ are confounded (correlation ≈ −0.96) and not identifiable
  individually, even noise-free; α is an exact offset of CMC abduction; k_flex is identifiable only with many frames at ≤ 1 mm
  noise; participant segment lengths and base offsets are identifiable at mm level (`docs/reports/m3b-identifiability.md`).
  **Consequence:** a calibratable Ec should fit the effective MCP/IP hinge axis directly (or fix β or γ) instead of both.
- **Contact surfaces:** the M3a passing pulp solutions touch on the permitted pulp patches (`allowed_contact`); Ec's lateral
  solution touches the wrong surface; most tip passes are excessive interpenetration under the capsule contact model.
- **Tip pinch:** for ring/little the thumb IP sits on whatever upper bound is set (95/80/70°): boundary-dependent; index uses
  IP ≈ 60° independent of the bound (`docs/reports/m3b-tip-ip-sensitivity.md`).
- **Evidence level of everything so far: R0.** No R1/R2 data exists yet.

## 5. Known limitations
Idealised intersecting orthogonal CMC axes; uncalibrated α, β, γ and coupling; legacy segment lengths and base positions;
illustrative pad and capsule radii; provisional per-pinch-type thresholds; heuristic choice of the 5th DOF axis; no
soft-tissue contact model.
