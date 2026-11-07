# Engineering handoff — M2b opposition diagnostics (2026-11-07)

Branch `m2b-opposition-diagnostics`. Model **0.5.0**. Canonical DOF count and joint order unchanged; anatomy not validated.
Main reports: `docs/reports/m2b-summary.md` (interpretation, images), `docs/opposition-spec.md` (definitions).

## Implemented
- **Legacy signed MCP abduction (P0):** stored q05/q09/q13/q17 = v0.2 signed rotation, positive = toward the little finger
  for every long finger. Semantic `finger_spread` = sign_f · q (index −1, middle −1 = radial-positive by definition, ring +1,
  little +1). `joint_conventions` recorded in data files. Model ≤ 0.4 files are detected and must be converted explicitly
  (`gesture_os.conventions.convert_sequence`); evaluation and the browser refuse mixed or old conventions. Spread preset
  values for index/middle were negated so the geometry is unchanged. Tests: Open, Spread, each finger individually, both hands.
- **Opposition revision 3 (P0):** auditable spec; three pinch types (pulp, tip, lateral); local pad frames; curl = Σ positive
  MCP/PIP/DIP flexion with per-joint values; geometric sideways tilt; per-joint limit diagnostics against the solver bounds;
  collisions for all moving chains; outputs renamed (`passes_provisional_checks`, never "natural").
- **Thumb hyperextension (P0):** exploration bounds MCP −15…90°, IP −20…95°, plus lower-bound sensitivity 0/−10/−20/−35°.
  Visualization ranges are kept separately. Unit tests confirm negative flexion = extension direction.
- **CMC perturbation (P0):** ±5 mm and ±10 mm (stress) per axis, with CMC displacement reported relative to wrist, index MCP
  and other finger bases.
- **Relaxation R0/R1/R2 (P0)** under the same collision and check model.
- **Solver verification (P0):** `tools/solver_benchmark.py`; shared engine `coordinate_descent` with seeds, evaluation caps and
  termination reasons.
- **Matched B/E study (P1):** `tools/m2b_study.py` (26 conditions × 2 variants × 4 fingers × 6 starts = 1,212 starts) plus
  `tools/m2b_polish.py` (interior-margin polish, evaluation unchanged).
- **Browser:** Opposition tab rebuilt (conditions, B/E, best/median/worst, polished solutions, live checks and limit list
  under the selected condition).
- **Validation plan (P1):** `docs/validation-plan.md`.
- **v0.2 archive (P0): NOT DONE.** ZIP still not received; `legacy/` is prepared.

## 1. `spec/opposition.json` (revision 3), summary
Pad: centre at 60 % of the distal segment; radii thumb 8.5, index 6.8, middle 7.0, ring 6.6, little 6.0 mm (illustrative);
tip radius = 0.8 × pad. Capsules: phalanges 6–10 mm, palm 12 mm, 7 palm edges; exclusions per spec. Checks (status ·
threshold): surface contact (undecided · |sep| ≤ 2 mm), normal mismatch (retained metric · ≤ 30°), facing (provisional ·
≤ 30°), no hook (provisional · DIP − PIP ≤ 10°), curl (exploratory · ≤ 170°; sensitivity 120/150/170/190), sideways tilt
(undecided · ≤ 15°; sensitivity 15/25/35), self-intersection (required · ≤ 1 mm), limit margin (required · ≥ 5 % of range),
thumb palmar (provisional · Z ≥ 0). Solver bounds, relaxation postures and CMC perturbation sizes are in the same file.
Full definitions: `docs/opposition-spec.md`.

## 2. Thumb joint axes and positive signs (zero pose, palm frame; generated table in `docs/opposition-spec.md` §7)
- A/C/D (M1 axes): CMC flex about +Z → tip moves ulnar-distal (−0.57, +0.82, 0). CMC abd about (0.573, −0.819, 0) → palmar
  (+Z). MCP and IP flex about the carried local Z → ulnar-distal. C/D: MCP abd about local X (before MCP flex) → palmar.
  D: + axial rotation Ry(1.0 · cmc_flex) about the metacarpal.
- B/E (40° elevation, 60° pronation offset, 60° hinge tilt): CMC flex axis (0.233, −0.894, 0.383) → tip (−0.74, +0.09, +0.66),
  ulnar and palmar. CMC abd axis (0.743, −0.090, −0.663) → tip (+0.23, −0.89, +0.38), mostly PROXIMAL. MCP/IP axes tilted
  60° toward palmar. **Conflict:** in B/E, CMC abduction no longer moves the thumb out of the palm plane as conceptually approved.

## 3. Visual comparison
`docs/reports/m2b-summary.md` §6: B vs E for thumb–index and thumb–little, baseline and the −35° extension condition
(images in `docs/reports/img/`).

## 4. Best results and optimizer variability (baseline cost over 6 starts: best / median / worst)
B: index 4.25/5.09/10.81, middle 6.02/8.48/10.47, ring 8.07/9.26/11.91, little 11.53/15.23/23.98.
E: index 3.12/5.73/15.01, middle 2.51/5.42/8.40, ring 1.84/5.55/11.57, little 2.91/10.02/10.58.
All 1,212 starts: 979 stopped at step tolerance, 233 at the 8,000-evaluation cap. Stage 1: 0 starts pass in any
condition. Stage 2 (polish): 5/202 pass, all variant E with thumb extension allowed (table in summary §5).

## 5. Solver recovers known-reachable targets
Landmark IK recovery 100 % per start (median 0.01–0.02 mm). Planted feasible pinch: 75 % per start, 100 % best of 3
(B and E, all fingers). Single starts are budget-limited, so the study used 6 starts and reports variability.

## 6. Separate effects (mean best cost over fingers, B / E; baseline 7.47 / 2.59)
- **Thumb extension:** exploration 4.67 / 0.41; lower −10° 5.93 / 0.78; −20° 4.40 / 0.37; −35° 2.84 / 0.09. Largest effect;
  every pass needs it.
- **CMC ±5 mm:** B 6.75–8.33, E 1.84–3.12 (palmar Z+ best, Z− worst). ±10 mm stress: E 1.50–4.23. No passes.
- **Relaxation:** R1 7.47 / 2.64; R2 7.54 / 2.40. Negligible.
- **Curl limit (re-optimized):** 120° 15.19 / 9.59; 150° 9.52 / 3.68; 190° 6.04 / 2.06. Strongly binding.
- **Tilt limit 25°/35°:** 7.32 / 2.51, the same as each other. Not binding.
- **Pinch type:** tip 7.47 / 5.62; lateral (index) 4.41 / 5.09. Pulp is easiest.

## 7. Verified (executed in this session)
- `python -m pytest -q` → **138 passed**.
- `npx vitest run` → **156 passed**, including FK parity, variant parity and opposition parity for every pinch type, relaxation,
  bounds mode and 19 study solutions (all 5 passing ones).
- `tsc` clean; static and single-file builds succeed. Headless Chromium: Opposition tab loads, conditions switch, live checks
  match stored results (E–little −35° passes, E–index −35° fails on tilt 15.1°), no console errors.
- **CI: not observed for this branch** (the session's GitHub CLI token is invalid). Owner to check the Actions tab.
- Remaining failures: none in the test suites. Study: B fails everywhere; E passes only with extension and only marginally.

## 8. Recommendation
Keep the 4-DOF canonical GOS-Hand-1 baseline unchanged (control, compatibility). Prepare, but do not adopt, a candidate
anatomical model proposal based on E (21 DOF + coupled CMC rotation + explicit thumb MCP/IP extension range), conditional on:
(a) resolving the B/E CMC-axis semantics conflict; (b) a constrained solver (SQP or augmented Lagrangian) and pad-radius
sensitivity rerun; (c) comparison with measured reference pinches.

## Limitations
Illustrative radii and capsule model; provisional or undecided thresholds; heuristic optimizer (evidence, not proof, of
infeasibility); B/E parameters come from the M2 sweep, not calibration; no real data; v0.2 parity still pending.

## Questions for ChatGPT
1. Approve treating stored MCP abduction as the legacy signed rotation (model 0.5.0) and the middle finger's spread as radial-positive?
2. B/E CMC-axis conflict: re-derive CMC axes so abduction stays out-of-plane, or redefine the CMC DOF meanings for the candidate model?
3. Authorise a constrained solver and a pad-radius / curl-threshold sensitivity rerun before the candidate-model proposal?
4. Is thumb MCP/IP hyperextension of up to about −30° acceptable for exploratory models, or should the candidate stay within −20°?
5. Pinch types in product scope (pulp, tip, lateral)? This decides which contact geometry matters most.
6. Please upload the v0.2 ZIP (still pending) for archiving and legacy parity tests.

## Next milestone
M3a: constrained-solver rerun with pad-radius and threshold sensitivity, resolution of the CMC-axis semantics, a candidate-model
specification (not adopted), v0.2 archive and parity tests, and preparation for reference-pose data per `docs/validation-plan.md`.
