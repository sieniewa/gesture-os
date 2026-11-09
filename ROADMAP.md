# Roadmap

Software-only phase. No hardware selection, no sensor-model training.

## M0 — Persistent foundation ✅ (v0.3.0)
Repository, shared model spec, Python reference, browser Hand Lab, parity tests, CI.

## M1 — GOS-Hand-1 baseline migration ✅ (v0.4.0, branch `m1-gos-hand-1-migration`)
Legacy geometry, approved joint order, bounds separation, proposed thumb/wrist conventions, explicit reflection,
undecided ring, versioned metrics (legacy + proposed v1). Remaining: approvals (see `docs/DECISIONS.md`).

## M2 — Thumb opposition study ✅ (v0.4.1, branch `m2-thumb-opposition-study`)
Variants A–E, pinch metrics, browser Opposition tab, metric renaming, legacy splay. Finding: no variant yields a natural pinch
under legacy bounds; see `docs/reports/m2-summary.md`.

## M2b — Opposition diagnostics ✅ (v0.5.0, branch `m2b-opposition-diagnostics`)
Legacy signed abduction + finger_spread, opposition revision 3, solver benchmark, matched B/E study (1,212 starts) and
polish. Finding: E plus thumb extension yields 5 marginal passes; B never passes. See `docs/reports/m2b-summary.md`.

## M3a — Corrected CMC axes + constrained solver ✅ (branch `m3a-cmc-axes-constrained-solver`)
v0.2 archived + legacy regression; Bc/Ec corrected construction; SLSQP solver; sensitivity study. Finding: no pulp pinch
without thumb extension; passes sit at joint bounds; Ec contacts over the palm. See `docs/reports/m3a-summary.md`.

## M3b — Contact surfaces, fitting, reference readiness ✅ (branch `m3b-reference-calibration`)
ContactSurface model + inspector, IK fitting + identifiability, reference schema, pilot protocol, dataset licences, wrist conversion.

## M4 — Unified contact geometry, effective axes, first real data ✅ (branch `m4-real-data`)
contact-v1 active (sphere-v0 legacy, historical values reproduced), effective-axis thumb parameterisation with identifiability
reports, RGB-HJK integrated and evaluated (R1, held-out subjects and repetitions), BHaM audited with a small adapter, dataset
registry, pilot capture instructions. Handoff: `docs/handoffs/2026-11-07-M4-real-data.md`.

## M5 — Trustworthy real-data interpretation, first thumb validation ✅ (branch `m5-real-data-semantics`; Phase-A recording pending)
RGB-HJK semantics corrected (included angles, ID conflict documented, M4 outputs kept as PRE_SEMANTIC_AUDIT), MCP gap
reassessed in observation space, contact-v1 normal-opposition metric (revision 6), BHaM functional thumb-axis study on B002
with C/Beff/Eeff and CMC model comparison, Phase-A capture tooling. Handoff: `docs/handoffs/2026-11-07-M5-real-data-semantics.md`.

## M6 — Provenance, splay calibration, contact diagnostics r7, B002 uncertainty ✅ partial (branch `m6-multi-participant`)
Done: RGB-HJK provenance (adapter@3), neutral-splay calibration study (S0 stays canonical), contact-v1 revision 7, BHaM
multi-participant thumb study (28 participants). **Pending:** Phase-A recording (developer). **Open:** BHaM k sign (chirality).
Handoff: `docs/handoffs/2026-11-07-M6-multi-participant.md`.

## M7 — Chirality, uncertainty, priors ✅ (branch `m7-chirality-uncertainty`; Phase-A pending)
BHaM hand side adjudicated (M6 cue defect fixed; Filtered left arms source-mirrored), robust k solver, signed k resolved
(28/28 negative), uncertainty components, experimental effective-axis prior, held-out-participant comparison, splay
feasibility (S0 kept), Phase-A workflow, product capability note. Handoff: `docs/handoffs/2026-11-09-M7-chirality-uncertainty.md`.

## M8 — Next (proposed, needs authorisation)
1. Phase-A sessions A and B (developer) through `tools/phase_a.py`.
2. Decide the signed-k prior and the effective-axis prior use (architect review).
3. Calibration protocol: population prior as the start, per-participant calibration from a short task set (the LOPO result
   shows the gain comes from calibration).
4. Observable feature layer definition (product note §3) next to GOS-Bench-1.
5. An observation that constrains thumb MCP abduction independently (before any Eeff decision).

## M3a — (original proposal, superseded)
Constrained solver, pad-radius and threshold sensitivity, CMC-axis semantics for B/E, candidate-model spec (not adopted),
v0.2 archive and parity, reference-data preparation.

## M2b (original follow-up list, superseded)
- Thumb ROM incl. IP/MCP hyperextension (literature-based visualization or anatomical bounds).
- CMC base-position sensitivity; non-neutral companion fingers during pinch; rubric thresholds approval.
- Decide whether a revised 4-DOF axis set (B) or a 21-DOF/coupled model (C–E) should become a GOS-Hand-1 candidate.

## M1b — Legacy parity (blocked: needs v0.2 source in repo)
- Archive the v0.2 SDK under `legacy/` (read-only); numerical parity tests old FK → new FK through the documented
  frame conversion (origin shift, dorsal→palmar flip, thumb axis relabelling).

## M1c — Calibration and thumb model research
- Per-participant segment lengths and bounds; calibration file format.
- 5-DOF thumb (MCP abduction) and coupled CMC pronation as optional model variants behind a flag (needs authorisation).

## M2 — GOS-Bench-1 evaluation pipeline
- Implement benchmark protocol definitions (splits, alignment modes, metrics incl. PCK, per-finger and per-joint breakdowns).
- Experiment manifests (config + data hash + code version) and reproducible report generation.
- Rigid / scale alignment options (Procrustes) reported separately from wrist-relative metrics.

## M3 — Real dataset adapters
- Optical ground truth adapters (e.g. MediaPipe/mocap exports) with IK to joint angles plus uncertainty.
- Public hand-pose datasets via adapters (licence permitting); strict provenance labelling.

## M4 — Gesture layer prototyping (I01–I08 aligned)
- Gesture vocabulary playback and labelling, activation and cancellation simulation, Privacy Lock state visualisation.

## Open technical debts
- Inverse kinematics (landmarks → joint angles) not implemented.
- Uncertainty is displayed per joint but not propagated to landmark covariance.
- Python desktop viewer not reconstructed (browser lab supersedes it; confirm this is acceptable).
