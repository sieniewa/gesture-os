# Engineering handoff — M3a: corrected CMC axes, constrained solver, v0.2 archive (2026-11-07)

Branch `m3a-cmc-axes-constrained-solver`. Canonical model file unchanged (0.5.0, 20 DOF); opposition revision 4.
**Main answer:** corrected thumb axes plus constrained optimisation do **not** resolve the pinch failure without relying on thumb
extension. Details: `docs/reports/m3a-summary.md`.

## Required outputs
1. **Corrected CMC-axis specification:** `docs/cmc-axes-spec.md`. The CMC axes stay anchored to the palm (flexion about the palm
   normal, abduction about the in-plane perpendicular axis); resting elevation α and pronation β are applied after the CMC
   rotations; the coupling is axial rotation about the metacarpal. Variants `Bc`, `Ec` keep the M2 parameter values (α 40°,
   β 60°, γ 60°, k_flex 1.0) so only the construction changes.
2. **Finite-difference direction/sign report:** `docs/reports/m3a-fd-sign-report.md` + `python/tests/test_cmc_semantics.py`.
   Bc/Ec: CMC flexion 100 % in-plane and 100 % ulnar; abduction 100 % palmar (400 samples each, both hands). M2 B/E fail
   (flexion in-plane fraction min 0.38; ulnar-directed in only 76–79 %). The coupling rotates the pad about the metacarpal
   axis without moving the metacarpal (tested).
3. **B vs E constrained-solver comparison:** `docs/reports/m3a-study.md` (16 conditions × 2 variants × 4 fingers × 6 starts plus
   a heuristic baseline; 780 starts).
4. **Reachable/unreachable solver tests:** `docs/reports/m3a-solver-comparison.md`. Constrained: planted reachable pinches
   45/72 per start, 21/24 best-of-3; heuristic 0/72 under the same 8,000-evaluation budget. Both report no success on the two
   provably unreachable targets (−40 mm overlap, +400 mm separation).
5. **Sensitivity (passing starts / 6, pulp):** control 0 for both. Modest extension (−15/−20°): Ec index 3, Bc middle 1.
   Stress (−30°): Ec index/middle/ring 4, Bc index 3. CMC ±5 mm, pad ×0.8/×1.2, curl 150/190°: 0 everywhere, with Ec failing
   the same three checks. Tip (no extension): Ec middle 5, ring 3, little 6. Lateral: 0.
6. **Images:** `docs/reports/m3a-summary.md` §6 (pulp, tip and lateral; Bc vs Ec; control, extension, passing cases).
7. **Failure reasons:** per-check violation magnitudes for every condition, variant and finger in `m3a-study.md`. Control
   pattern: contact +0.1–1.9 mm, normal mismatch +17–72° beyond 30°, facing +6–27°; thumb IP always driven to its lowest
   allowed value.
8. **Legacy regression:** v0.2 archived verbatim (`legacy/v0.2/`, ZIP SHA-256 8ac4b0dd…716f, per-file checksums verified on
   every run). Archive's own suite: 24 tests, 23 pass here, 1 needs `tkinter`. 123 regression tests pass. Reimplementation =
   archived output (< 1e-12 m); the current model reproduces the legacy fingers, wrist and thumb CMC/MCP exactly; overlay L02
   reproduces v0.2 completely. Findings: legacy thumb q00/q01 meanings swapped relative to current; legacy wrist-deviation sign
   handedness-dependent (+ = ulnar for right hand, radial for left).
9. **Python/browser parity:** pytest **297 passed**; vitest **193 passed**: FK, variants (incl. Bc, Ec, L02), opposition
   metrics for all pinch types, pad scales, separate MCP/IP extension bounds, and 16 M3a study poses (all < 1e-9 m / 1e-6 rad).
10. **CI and limitations:** CI FAILED on the M3a branch and on merge commit b6e24d4 (`sieniewa/gesture-os#4`). Cause: the
    archived v0.2 SDK ships its own `.gitignore` (`examples/generated/`), so 3 archive files were never committed and the
    checksum regression test failed in CI's clean checkout (it passed locally, where the files existed). Fixed on branch
    `fix-ci-legacy-archive` (files force-added; clearer test message). Verified in a fresh clone: pytest 297 passed, fixtures
    fresh, npm ci + typecheck + vitest 193 passed + build OK. Limitations below.
11. **Candidate-model specification:** `docs/candidate-model-Ec.md`, marked EXPERIMENTAL. Promotion criteria status: semantics
    met; reachable-case solving partly; plausible configurations NOT met; extension independence NOT met; independent
    measurements not started. **No promotion requested.**
12. **Validation proposal:** `docs/validation-plan.md` §4b: participant-specific geometry → reference pinch library (pulp
    index/middle first) → IK model fitting (not optimisation to checks) → thresholds derived from measured distributions with
    held-out participants → decision rule.

## Also implemented
- Spread conventions approved as specified: tests for all four fingers, both hands, neutral and splayed (27 tests); explicit
  left/right mapping (same table; anatomical, not world, directions).
- Per-pinch-type provisional contact references (tip 45°, lateral 40°, pulp 30°), `pad_scale`, separate thumb MCP/IP lower bounds.
- Browser Opposition tab shows the M3a study (constrained vs heuristic, violations, extension flags, live checks under the same
  condition). Preview: https://claude.ai/artifact/SSWWV1ym5ppd73qbr5uKRa

## Key findings
- No pulp pass without thumb extension (either variant, any CMC/pad/curl condition).
- All pulp passes use the full extension allowed and have ≥ 3 joints at the edge of their range.
- **Ec's passing pulp contacts lie over the palm** (43–73 mm from the wrist, proximal to the MCP row). The checks do not
  constrain contact location.
- Ec tip passes without extension, but at the thumb IP upper limit and close to the provisional 45° tip threshold.

## Limitations
Legacy uncalibrated geometry; idealised orthogonal intersecting CMC axes; α, β, γ and coupling from the M2 sweep (not data);
illustrative capsules and pads; provisional per-type thresholds; constrained solver solves 88 % of planted problems best-of-3
(not 100 %); no contact-location criterion; no measured data.

## Questions for ChatGPT
1. Accept the conclusion that further optimisation on uncalibrated geometry is not informative, and move to measured
   reference data and IK fitting (validation proposal §4b)?
2. Add a **contact-location** plausibility criterion (e.g. pulp contact distal to the MCP row and palmar of the finger plane)?
   Which reference?
3. Should α, β, γ and the coupling be re-derived from data, or should a small re-sweep under the corrected construction be run
   meanwhile (clearly labelled)?
4. Tip pinch: is thumb IP flexion near 90° acceptable as a representative tip-pinch posture, or should the tip contact
   reference be tightened?
5. Approve the per-pinch-type thresholds as provisional placeholders (pulp 30°, tip 45°, lateral 40°)?
6. Legacy wrist deviation: confirm the handedness-aware conversion for any legacy datasets.

## Next milestone (proposed)
M3b: contact-location metric; IK fitting tool (landmarks → joints, incl. variants); data-collection readiness (schema, protocol,
consent questions) per the validation plan; optional labelled re-sweep of α/β/γ under the corrected construction.
