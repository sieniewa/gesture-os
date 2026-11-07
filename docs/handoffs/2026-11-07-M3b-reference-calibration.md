# Engineering handoff — M3b: contact surfaces, IK fitting, reference-data readiness (2026-11-07)

Branch `m3b-reference-calibration`. Canonical 20-DOF model unchanged; Ec not promoted. **All evidence so far is R0 (synthetic).**

## Implemented
1. **Contact surfaces** (`spec/contact_surfaces.json` v1, `gesture_os/contact.py`, TS `web/src/core/contact.ts`): bones as
   capsules with local frames (t, n, b); side/cap patches; permitted patch pairs per pinch type (pulp: distal pulps; tip:
   distal caps; lateral: thumb key pad vs index radial side, proximal phalanx primary, middle secondary). Per pose: exact nearest
   contact, signed gap/penetration, local (s, φ) of each contact point, on-patch flags, normal vs patch centre, sampled patch
   distance, participating segments, collisions excluding the permitted contact, wrist-relative diagnostics. States:
   allowed_contact / wrong_surface / no_contact / excessive_penetration. Provenance always "inferred_from_geometry_model".
2. **Contact inspector** in Hand Lab (Opposition tab): state, per-patch details, collisions, patches drawn in 3D.
3. **Tests:** 11 synthetic-geometry tests (correct patch, wrong surface, no contact, excessive penetration, pinch types with
   different valid regions, lateral, exact capsule geometry, left-hand reflection). Edge case found and fixed: exactly parallel
   bones now contact at the midpoint of their overlap.
4. **Reference schema** `gesture-os/reference-session@1` + validator + synthetic R0 example (evidence level vs source kind, no
   identifying fields, consent gating, validity masks, observed vs model-inferred contact, R2 needs calibration uncertainty).
5. **Dataset feasibility/licences:** `docs/reference-datasets.md` (FreiHAND, InterHand2.6M, Re:InterHand, MANO, ARCTIC, GRAB,
   ContactPose, DexYCB). Several official pages were unreachable from this session; those cells are marked unverified. No downloads.
6–7. **Fitting tool** (`gesture_os/fitting.py`): joints, root pose, length scales, base offsets, α/β/γ/k_flex; separate loss terms
   (landmark, contact, prior, limits, temporal); sparse least squares; multi-start; train/test split; identifiability judged from
   observation rows only. 8 planted-parameter recovery tests.
8. **Identifiability report** (`docs/reports/m3b-identifiability.md`).
9. **Pilot protocol** (`docs/pilot-protocol.md`): tasks, measurements, ethics, consent, withdrawal, data minimisation.
10. **Legacy wrist conversion:** versioned `WristConversion` spec; ± deviation and flexion on both hands; fixtures hold the
    archived original and the converted result (16 cases).
11. **Candidate spec** updated (`docs/candidate-model-Ec.md` §4b), still experimental.
12. **Parity:** Python **345 passed**; browser **226 passed** (incl. 33 contact-model parity cases). Fixtures fresh; build OK.
    Actual GitHub CI for this branch: not yet observed.

## Evidence from actual measurements
**None.** No R1 or R2 data has been collected or downloaded. Every result is synthetic (R0).

## Key findings (R0)
- **β and γ are confounded** from landmarks (correlation ≈ −0.96; neither identifiable alone even noise-free). α is an exact
  offset of CMC abduction. k_flex is identifiable only with ≥ 20 frames at ≤ 1 mm noise. Lengths and base offsets: mm-level.
- **Joint angles at 2 mm landmark noise:** median error ≈ 2.8°, only 44–49 % of joints identifiable within 5°, worst 26–31°.
- **Contact:** the M3a pulp passes (Ec index, Bc middle) touch on permitted pulp patches; Ec lateral touches the wrong surface.
- **Tip pinch:** ring/little thumb IP follows whatever upper bound is set (boundary-dependent); index uses IP ≈ 60°.
  27 of 30 tip "passes" are excessive interpenetration under the capsule model: **the opposition checks (pad/tip spheres) and the
  contact model (capsules) are geometrically inconsistent.**

## Unresolved anatomical assumptions
Legacy uncalibrated geometry; idealised CMC axes; capsule radii and patch sizes illustrative; angular placeholders (30/45/40°)
research-only; no soft-tissue model; contact inferred, never observed.

## Decisions required from ChatGPT
1. Harmonise opposition checks onto the capsule contact surfaces (and retire the separate pad/tip spheres)?
2. Re-parameterise Bc/Ec to fit the effective MCP/IP hinge axis directly (β/γ confound), or fix β or γ?
3. Licensing posture: research-only use of non-commercial datasets (FreiHAND, InterHand2.6M, ARCTIC, GRAB, MANO), or only
   permissively licensed data? Which dataset first for an R1 pilot (suggestion: DexYCB or InterHand2.6M, licence permitting)?
4. Ethics route, participant number and reference modality for the own pilot capture (`docs/pilot-protocol.md` §7).
5. Allow the session network to reach the official dataset/licence pages (FreiHAND, MANO, arXiv, InterHand2.6M project)
   so the unverified cells can be checked?

## Next milestone (proposed)
M4: harmonised contact/opposition geometry; hinge-axis re-parameterisation; R1 pilot with an approved dataset or own capture.
