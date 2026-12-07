# Roadmap

Software-only phase so far. No hardware selected or purchased, no sensor-model training on own data. M14 moves the priority
to physical hardware evidence (owner actions first).

## Product generations (M14; capability view, no dates)
Milestones below stay the engineering history. Details, exit criteria and risks: `docs/m14/generations.md`.

| gen | name | status |
|---|---|---|
| G0 | Scientific foundation | largely done (M0–M13); M7 items open (Phase-A capture, abduction-resolving data) |
| G1 | Physical sensor demonstrator | **blocked at H0**: outreach R1–R4 DRAFT; then acquisition authorization, H1 bench, H2 review |
| G2 | Gesture controller | not started (needs G1 incl. H2; E1 gates; receiver; reviewed E1b gate) |
| G3 | Personal interface platform | not started |
| G4 | Multimodal wearable | not started |
| G5 | Personal motor interface | vision |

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

## M7 — Next (proposed, needs authorisation)
1. Resolve the BHaM recorded-side / chirality question (signed k), then set effective-axis priors from the 28-participant study.
2. Phase-A sessions A and B recorded by the developer and processed (`tools/process_capture.py`).
3. Abduction-resolving reference data (multi-view or markers) before any splay change.
4. Population effective-axis estimates only after multi-participant evidence.

## M8 — Sensing architecture feasibility ✅ (branch `m8-sensing-feasibility`, research only)
Evidence registry (25 sources), observability matrix, dataset/licence inventory, feasibility scoring with sensitivity,
GRABMyo cross-day/user baseline, ring observability, experiment designs E1–E3. Shortlist: sEMG band (+IMU), alternative
active acoustic band. Handoff: `docs/handoffs/2026-11-24-M8-sensing-feasibility.md`.

## M9 — sEMG + IMU rig design and procurement readiness ✅ (branch `m9-semg-rig-design`; nothing purchased)
GRABMyo audit (M8 reproduced; bipolar fragility, negative transfer), E1 gates + evaluator, data manifests + provenance checker,
real-time core (`gesture_os/rt`), live viewer, replay harness, requirements, three rig designs, safety/power, sync spec,
protocols, BOM with sourced price indications. Handoff: `docs/handoffs/2026-12-03-M9-semg-rig-design.md`.

## M10 — Acquisition verification and E1a readiness ✅ (branch `m10-acquisition-verification`; nothing purchased)
Transport-capability table (Cyton + Daisy NO-GO; PiEEG-16 native capture CANDIDATE), costs and RFQs, safety-review package +
wear gate, layouts + emg-session@2, bench protocol + analysis, calibration study, E1 evaluator v2, interaction safeguards,
go/no-go (`docs/m10/go-no-go.md`). Handoff: `docs/handoffs/2026-12-04-M10-acquisition-verification.md`.

## M11 — B1 bench readiness and activation safety ✅ software part (branch `m11-b1-bench-readiness`; nothing purchased)
B1-min package (bench vs wear separated), compatibility from source, PiEEG licence audit, borrowing and reviewer pathways,
phantom-bench protocol v2 with capture tool and simulated self-test, activation strategies A–D, calibrated rejection,
calibration feasibility, E1 statistics revision 2, go/no-go (`docs/m11/go-no-go.md`). Hardware tests (T1–T14) BLOCKED:
no purchase or loan authorized. Handoff: `docs/handoffs/2026-12-04-M11-b1-bench-readiness.md`.

## M11b — Unknown-gesture rejection, safe release, timing verification ✅ software part (branch `m11b-unknown-rejection`; nothing purchased)
Two-level inter-chip timing protocol (BG7/BG7b/BG14) with logic-analyser analysis; unknown-gesture study A–D on unseen
categories (not solved); release-latency decomposition and stop-only fast release detector (A6 NOT DEMONSTRATED);
post-re-donning lower-bound analysis (P2 NOT DEMONSTRATED); E1 statistics revision 3; final purchase request (NTE 1,600 USD);
go/no-go (`docs/m11b/go-no-go.md`). Handoff: `docs/handoffs/2026-12-05-M11b-unknown-rejection-timing.md`.

## M12 — Physical acquisition preparation ✅ software part (branch `m12-acquisition-prep`; nothing purchased, no equipment used)
H0 procurement/loan/reviewer status (all requests DRAFT), H0–H4 gate sequence and evaluator, inter-chip sync prerequisite
(8-step timing sequence, sync verdicts, fallbacks F1–F5, channel-scope labels), logic-analyser requirements + LA0, safety
addendum S12.1–S12.4 (independent patient-isolation assessment), E1 statistics revision 4 (A1 pooled, P2 claim types, A6 strict,
U1 screening, PS1 provisional), session-separability gate in the runtime, stored-result re-reading, PROPOSED clutch redesign,
go/no-go (`docs/m12/go-no-go.md`). Handoff: `docs/handoffs/2026-12-05-M12-acquisition-prep.md`.

## M13 — Owner-mediated outreach and bench readiness ✅ software part (branch `m13-bench-outreach`; nothing sent, purchased or measured)
Outreach record with DRAFT/SENT/REPLIED/VERIFIED evidence states and send-ready R1–R4 (incl. clock topology and test points),
C1 bounded discrete steps (APPROVED default E1b research strategy; R0 tests), E1 statistics revision 5 (U1 families +
cluster-aware bound + background exposure, P2 population-pooled report, A1 equal thirds) with DRAFT protocols, per-restart
correction research evaluator (proposal only), go/no-go (`docs/m13/go-no-go.md`). Not physical validation.
Handoff: `docs/handoffs/2026-12-05-M13-bench-outreach.md`.

## M14 — Strategic vision and physical execution ✅ documents + outreach package; physical part OPEN (branch `m14-vision-physical`)
Product vision, ADR-001 (interface audit; interaction layer kept sensor-agnostic, enforced by a test), generations G0–G5,
research directions RD1–RD5, product experiments A–C (specifications only), initial business strategy, decisions and risks,
send-ready outreach package with owner checklist (`docs/m14/`). Nothing sent, purchased, borrowed or measured.
Handoff: `docs/handoffs/2026-12-06-M14-vision-physical.md`.

**Physical part (next, G1; `docs/m14/physical-milestone.md`):**
1. Owner sends R1–R4 and records SENT / REPLIED / VERIFIED.
2. R2 decides the analyser and the sync path; loans preferred over purchase.
3. Verified quotes → owner cost review → separate acquisition authorization.
4. H1 bench on the exact configuration (LA0, T1–T14, timing), raw evidence kept; VERIFIED or failed (F3/F4).
5. H2 with a qualified reviewer before any body contact (S12.1, REF/BIAS, current paths, pre-wear verification); H3/H4 only
   afterwards, under a registered revision-5 plan; external commands disabled until a separately reviewed E1b gate.

## M14a — Independent audit fixes ✅ software only (branch `m14a-fail-closed-audit`; NOT a physical milestone)
Audit findings A–E from the architect's code inspection of `m14-vision-physical` @ 0650560: fail-closed acquisition
(continuity checks, invalid decisions, recovery interval), host-clock supervisor (freeze / timeout / lost STOP ack / kill switch,
no automatic reactivation), final C1 action boundary bound to the reviewed configuration, APPROXIMATE labels on clustered
intervals + proposed coverage study, PR integration strategy (`docs/m14a/`). Gates unchanged: H0 OPEN, H1/H2 BLOCKED.
Architect review 2026-12-07: CONDITIONALLY ACCEPTED. Targeted corrections in the same PR (#20): single supervisor send
pathway with receiver acknowledgements (STOP unconfirmed ≠ stopped), malformed acquisition input fails closed, live pipeline
forced onto `LIVE_POLICY` with faults written to the session event log, authorization-scope and revision-6 notes,
integration checklist (`docs/m14a/integration-checklist.md`; #12 CI blocker noted). Still software only.
Next major milestone: **G1a physical phantom bench** (real acquisition evidence), starting when R2 or a laboratory replies;
no new broad software milestone while outreach is pending.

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
