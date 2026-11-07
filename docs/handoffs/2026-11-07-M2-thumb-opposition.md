# Engineering handoff — M2 thumb opposition study (2026-11-07)

Branch `m2-thumb-opposition-study`. Model 0.4.1. The canonical 20-DOF GOS-Hand-1 baseline is **unchanged** (ordering,
geometry other than restored legacy splay, conventions). Input: "M1 Architecture Review and M2 Directives".

**Implemented**
1. v0.2 archive: **blocked**, ZIP not received. `legacy/` is prepared with the archive and parity-test plan.
2. Legacy natural splay restored (−0.100 / −0.025 / +0.040 / +0.120 rad as `(−sin s, cos s, 0)`). Thumb base direction keeps +X
   (radial). Regression tests: at zero pose the thumb MCP is radial and distal of the CMC; CMC flexion moves toward that hand's
   little finger; CMC abduction is palmar, on both hands.
3. Chirality: FK reports `chirality`; left-hand frames are reflections (det −1), never quaternions. No quaternion or cross-product
   is applied across the reflection (all math in the canonical right hand, then reflected).
4. Metrics: `gos-bench-1-v1` (approved) with `mpjpe_root_relative_mm` (primary), `mpjpe_rigid_aligned_mm` (diagnostic, no scale)
   and `pa_mpjpe_similarity_mm` (diagnostic, with scale). Edge cases tested: missing wrist reference, fewer than 3 points to align,
   invalid ground truth not counted against the model, mismatched model frames rejected.
5. Experimental variants (overlays in `spec/variants/`, canonical indices untouched): A (M1 baseline), B (revised axes and neutral
   orientation, 4 DOF), C (+ thumb MCP abduction `x00`, 21 DOF), D (C + coupled CMC axial rotation), E (exploratory B + C + D).
6. Coupled CMC pronation as an experimental option (general rotation entries `offset + Σ coef·q`).
7. Browser **Opposition** tab: variant/finger selection, load solved posture, live 8-check rubric, pad-normal markers, comparison table.
8. Reports: `docs/reports/m2-summary.md` (interpretation), `m2-thumb-opposition.md` (run 2), `m2-thumb-opposition-run1-rubric1.md`,
   `m2-thumb-length-diagnostic.md`.
9. Python–TS parity extended to variants (35 FK cases) and pinch metrics (26 cases).

**Verified** (executed in this session)
- `python -m pytest -q` → **115 passed** (was 84).
- `npx vitest run` → **151 passed** (was 88), including variant FK parity < 1e-9 m and opposition-metric parity.
- `tsc` clean; static and single-file builds succeed; headless Chromium: Opposition tab loads solutions, live rubric renders, no
  console errors.
- Study run 2: 21.4 min, 4 processes, deterministic (same results on re-run of the first configuration).
- Stored study metrics re-evaluated after the segment-distance fix: identical (max difference 0).
- CI: two WIP commits on this branch were expected to fail (fixtures pending); the final commit should pass. Not yet observed.

**Demonstration**
- Preview (this branch): https://claude.ai/artifact/SSWWV1ym5ppd73qbr5uKRa → Opposition tab → pick variant and finger → Load
  solved posture, or click a table cell. Move sliders to see the rubric update live.

**Key results** (details: `docs/reports/m2-summary.md`)
- M1 Pinch preset: tips coincide, but pads are 146° from opposed and the index is hooked. Not natural.
- **0/20 variant × finger combinations pass all provisional checks** (both runs).
- Pad opposition by variant: A 59–116°, C 61–92°, D 48–76°, B 30–74°, **E 15–31°**. Axis orientation plus coupled pronation is
  the main lever.
- Every solution pins a joint at a visualization bound; in 13/20 it is **thumb MCP/IP flexion at 0°** (the solver wants
  hyperextension).
- Thumb ×1.15/×1.30: no improvement (A worse). Thumb hyperextension allowed: pad orientation good for E (6–35°), but deep
  target-finger curl (> 170°) remains.

**Limitations**
- Pad/capsule radii and all rubric thresholds are illustrative and provisional, chosen by Claude. Several E failures are within
  1–2° of a threshold.
- The optimizer is heuristic (random restarts + coordinate descent); objective values are not monotone across nested variants.
- Non-target fingers are fixed at neutral; CMC base position not varied; no measured data; no soft-tissue or contact model.
- Rubric revision 2 was added after run 1 exposed optimizer exploits; both runs are kept.
- v0.2 legacy parity tests and the desktop-viewer archive are still pending the ZIP.

**Architecture decisions**
- Variants are overlays merged by a documented rule (Python `apply_variant`, TS `applyVariant`); added joints append after w01.
- Contact is judged at pads (centre at 60 % of the distal segment, normal = tip motion direction under distal flexion), not by
  landmark coincidence.
- Benchmark report fields use `_mm` (as requested); internal computation remains in metres.

**Questions for ChatGPT**
1. Approve, amend or replace the provisional pinch rubric and illustrative radii (`spec/opposition.json`)? In particular the
   170° total-flexion and 15° abduction limits.
2. Provide thumb ROM including MCP/IP hyperextension (visualization or anatomical bounds)? The study indicates the legacy 0°
   lower bounds block pulp pinch in this model.
3. Authorise a CMC base-position sensitivity study and relaxed companion-finger postures?
4. Which direction for a GOS-Hand-1 candidate: revised 4-DOF axes (B), or 21-DOF + coupled pronation (E)?
5. Legacy MCP abduction sign: does v0.2 use ulnar-positive for all fingers (`Rz(splay + abd)`)? See `legacy/README.md`.
6. Please upload the v0.2 ZIP so it can be archived and parity-tested.

**Next milestone**
M2b: apply the decisions above (ROM/hyperextension, rubric, CMC position), archive v0.2 and add legacy parity tests, then
re-run the study before proposing any change to the official GOS-Hand-1 model.
