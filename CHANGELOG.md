# Changelog

All notable changes. Model version = `spec/hand_model.json:model_version`.

## [M14a review] — 2026-12-07 — targeted corrections after the architect's review of PR #20 (software only; model unchanged; not a physical milestone)
### Added
- `Supervisor` single send pathway (`_send`): automatic acknowledgement registration with `receiver_id` (`Command.ack_token`,
  unique `<nonce>:<epoch>:<n>` tokens), `acknowledge(token, receiver_id, outcome)`, transport-accepted vs receiver-confirmed,
  `stop_status`, `unconfirmed`, `healthy`, `event_sink`; latched faults for wrong-receiver / mismatched acknowledgements,
  dispatch failure, undeliverable STOP, interaction error, supervision-thread error; stale-decision and non-live-decision refusal.
- `ContinuityMonitor`: malformed-input checks (quality schema, rate, empty block, shapes, non-numeric, sample counters,
  timestamps, block counter malformed or stalled), evidence source per fault and full fault records (`BlockCheck.entry`);
  `REPLAY_POLICY`, `ContinuityPolicy.live_strength`.
- `Pipeline(live=True, events=...)` (forces `LIVE_POLICY`, requires an event sink, writes `acquisition_fault` events);
  `WindowDecision.acquisition`; `SessionRecorder.write_or_log` (`unrecordable_block` events).
- `tests/test_m14a_review_corrections.py` (32); `docs/m14a/integration-checklist.md`.
### Changed
- `ActionDispatcher.dispatch` returns its outcome (callers that ignore it are unaffected).
- `Supervisor.sent()` removed (manual registration); `acknowledge` now requires the receiver id and outcome. M14a tests migrated.
- `Pipeline` rejects non-finite / non-positive rates and non-positive window or hop; fault records carry more fields.
- One M14a test fixture corrected (an in-block counter gap built with one counter too few is now, correctly, `sample_seq_malformed`).
- Docs: runtime-safety (review A/B/C, C0 lease requirement), clustered-intervals (candidates, evaluation requirements),
  DECISIONS (architect decisions 1–7), CLAUDE.md, ROADMAP.
### Unchanged
- Recording schema `emg-session@2`; statistical plans and values; gate targets; outreach (all DRAFT); H0–H4; no external action
  enabled; nothing purchased, measured or worn.

## [M14a] — 2026-12-07 — independent audit fixes: fail-closed acquisition, supervision, action boundary, statistics labels (software only; model unchanged; not a physical milestone)
### Added
- `gesture_os/rt/continuity.py` (`ContinuityMonitor`, `ContinuityPolicy`, `LIVE_POLICY`); `Block.quality`; `WindowDecision.valid`
  and `.fault`; `StreamingFilter.reset` / `settle_samples`; `Pipeline` continuity checks, recovery interval (`recovery_s`),
  `reconnect()`, `faults`.
- `gesture_os/rt/supervisor.py` (`Supervisor`, `SupervisorConfig`): host-clock deadlines, background thread, receiver
  acknowledgements, kill switch, operator reset.
- `ActionDispatcher` final C1 boundary (`c1_policy`, `interaction_config`, `open_session` / `close_session`, `kill` / `clear_kill`,
  `TargetSession`); `bounded.c1_config_fingerprint`.
- `gates_v2.CLUSTERED_INTERVAL_STATUS`, `REPORT_SCHEMA_R5_1 = gesture-os/e1-gate-report@7`.
- Tests: `test_m14a_fail_closed.py` (20), `test_m14a_dispatch_boundary.py` (10), `test_m14a_stats_labels.py` (2).
- `docs/m14a/` (README, runtime-safety, clustered-intervals, integration-strategy), handoff.
### Changed
- `InteractionManager.update`: an invalid decision disarms whatever is active and restarts all timing runs.
- `ActionDispatcher('enabled')` requires the C1 boundary and a gate bound to the configuration SHA-256 (the unbounded enabled path,
  never used, is refused; two M9/M10 tests now assert the refusal).
- Revision-5 gate reports: `@7` with APPROXIMATE labels on clustered intervals (values identical to `@6`); the P2 method text no
  longer says "conservative".
- README status (model 0.5.0, research-stage modules, no physical validation); CLAUDE.md map row + conventions; layering test
  covers `rt.supervisor` and treats `rt.continuity` as acquisition layer.
### Unchanged
- Hand model, fixtures, statistical plans (revisions 1–5), gate targets, outreach record (all DRAFT), H0–H4 state; decisions on
  clean contiguous streams; disabled / dry-run dispatch without a C1 policy; no external action enabled; nothing purchased,
  measured or worn.

## [M14] — 2026-12-06 — strategic vision, interface audit, roadmap generations, outreach package (documents + behaviour-neutral refactor; model unchanged; nothing sent, purchased or measured)
### Added
- `gesture_os/rt/decision.py` (`WindowDecision`, sensor-agnostic) and `gesture_os/rt/e1b_gate.py` (`E1B_SCHEMA`, `E1B_CHECKS`,
  `e1b_permitted`, moved unchanged); `tests/test_m14_layering.py` (the interaction layer must not import sensor-specific modules;
  re-export identity).
- `docs/m14/`: README, ADR-001 platform interfaces, vision (smallest V1 hypothesis), generations G0–G5, research directions
  RD1–RD5, product experiments A–C + sensor-free pilot (specifications), business strategy ([V]/[H]/[S]), physical milestone
  H0 → H1, decisions and risks, send-ready outreach package `outreach.md` with owner checklist.
- `ROADMAP.md`: product generations section; M14 entry with the open physical part.
- `test_m13_outreach.py`: the M14 package keeps the R2 questions and the DRAFT rule.
### Changed
- `pipeline.WindowDecision` and `safeguards.{E1B_SCHEMA, E1B_CHECKS, e1b_permitted}` are re-exports (same objects); `interaction`,
  `bounded`, `safeguards`, `actions` import from the new modules.
- `research/m13/outreach_status.json`: request `text` pointers now name `docs/m14/outreach.md` (states unchanged: all DRAFT);
  `docs/m13/requests.md` marked superseded.
### Unchanged
- Behaviour of every module, hand model, fixtures, gate targets, statistical plans (revisions 1–5), M8–M13 outputs;
  dispatcher disabled; external actions and body contact NO-GO; no hardware evidence.

## [M13] — 2026-12-05 — owner-mediated outreach readiness, C1 bounded steps, statistics revision 5 (research only; model unchanged; nothing sent, purchased or measured)
### Added
- Outreach record `research/m13/outreach_status.json` (`h0-procurement-status@2`: DRAFT/SENT/REPLIED/VERIFIED with evidence,
  quotes/loans, H0 checklist incl. clock topology and test points); `hgates.validate_outreach`, `hgates.confirmed_cost`;
  `tools/m13_outreach.py` (status / hash / record; evidence files refused inside the repo); send-ready `docs/m13/requests.md`.
- C1 bounded discrete steps: `gesture_os/rt/bounded.py` (`C1_ALLOWED`, `C1Policy`, `check_c1_config`, `C1Guard`),
  `InteractionConfig.pending_cancel_on_reject`, `InteractionManager.force_disarm`, `Command.params`,
  `ActionDispatcher(require_bounded=True)` (refuses unbounded/over-cap actions and continuous starts; `pointer_step` added to
  the non-destructive allowlist); `docs/m13/c1-bounded-interaction.md`.
- E1 statistical plan revision 5 (`research/m13/e1_statistical_plan.json`); `gates_v2` revision-5 procedures (report `@6`);
  DRAFT protocols `docs/m13/protocols.md`.
- `sync.per_restart_assessment` (per-restart correction research evaluator; proposal only); `docs/m13/per-restart-correction.md`.
- `docs/m13/` (README, go-no-go, requests, c1-bounded-interaction, per-restart-correction, protocols).
### Changed
- `post_activation_quiet` is also honoured by the built-in activation rule (no historical tool combined the two).
- `research/m12/h0_procurement_status.json` gains only a `superseded_by` pointer; `hgates.h0_status` reads the M13 record by default
  (the `@1` path is unchanged).
### Unchanged
- Hand model, fixtures, M8–M12 outputs, statistical plan revisions 1–4, gate targets (P2 90 %, ≤ 60 s, A1 99 %, U1 1 %);
  dispatcher disabled; external actions NO-GO; no hardware evidence.

## [M12] — 2026-12-05 — physical acquisition preparation (research only; model unchanged; nothing purchased; no equipment used)
### Added
- H0 procurement readiness record (requests R1–R4 all DRAFT, checklist, statements), request drafts, budget scenarios S0–S3 and
  the H0–H4 gate sequence (`research/m12/h0_procurement_status.json`, `research/m12/hardware_gates.json`,
  `gesture_os/sensing/hgates.py`, `docs/m12/procurement-status.md`, `docs/m12/requests.md`).
- Inter-chip synchronization prerequisite: `gesture_os/rt/sync.py` (logic-analyser transitions, SPI decode, clock relation,
  START phase, sync verdicts, LA0 acceptance, analyser requirements, channel-scope labels, 8-step evaluator),
  `research/m12/timing_sequence.json`, `tools/m12_timing_sequence.py` (selftest / requirements / run), simulated self-test (R0).
- Safety addendum S12.1–S12.4 (independent patient-isolation assessment; acquisition tests are not human-use approval).
- E1 statistical plan revision 4 (`research/m12/e1_statistical_plan.json`); `gates_v2` revision-4 procedures (report `@5`):
  A1 pooled claim with registered posture weights and frozen secondary flags, P2 claim types with design effect and disjoint
  calibration, A6 strict census with six events and separability, U1 one-sided screening, PS1 provisional levels;
  `calibration.p2_planning_row`.
- Session-separability gate: `InteractionConfig.require_release_detector`, `InteractionManager.set_release_detector`.
- `tools/m12_stored_evaluation.py`: stored M11b release/unknown outputs against the revision-4 gates (no new study).
- `docs/m12/` (README, timing-sync, procurement-status, requests, e1-statistics-r4, release-and-unknown, go-no-go).
### Changed
- `skew.evaluate_timing` accepts `correction_permitted` (default True = M11b behaviour); `m11_bench_run.timing_runs_from_manifest`
  factored out; safety checklist includes the M12 addendum.
### Unchanged
- Hand model, fixtures, M8–M11b outputs (M11b timing self-test reproduces byte-for-byte), statistical plan revisions 1–3,
  gate targets (P2 90 %, A6 100 ms); dispatcher disabled; external actions NO-GO.

## [M11b] — 2026-12-05 — unknown-gesture rejection, safe release, timing verification, final procurement request (research only; model unchanged; nothing purchased)
### Added
- Inter-chip timing two-level protocol: `gesture_os/rt/skew.py` (two-tone phase offsets, per-rate calibration, sequence-aware
  correction, DRDY/CS logic-analyser analysis, host-receive and timestamp checks, BG7/BG7b/BG14 evaluator),
  `research/m11b/bench_timing_gates.json`, runner subcommands `timing` / `timing-selftest`, simulated self-test (R0).
- Unknown-gesture study: background class and open-set scorers (`gesture_os/sensing/rejection.py`), command confirmation modes
  in `InteractionManager`, `tools/m11b_unknown_study.py` (unseen categories, frozen dev selection, re-donning, episodes).
- Release latency: `gesture_os/rt/release.py` (causal envelope, stop-only `EnvelopeReleaseDetector`, six release events),
  `InteractionManager.external_release`, `tools/m11b_release_latency.py`.
- Calibration: `EXTENDED_CALIBRATION` class, `recognition_status` (lower-bound rule), `interaction_mode_after_calibration`
  (default-deny); `tools/m11b_redonning_calibration.py`.
- E1 statistical plan revision 3 (`research/m11b/e1_statistical_plan.json`); `gates_v2` revision-3 procedures (report `@4`).
- Final B1-bench purchase request with not-to-exceed amount (`research/m11b/b1min_purchase_request_final.json`); `docs/m11b/`.
### Changed
- Bench session analysis: BG7 raw offset is report-only; BG7b/BG14 listed as pending the timing protocol (`timing_rules="m11b"`).
### Unchanged
- Hand model, fixtures, M8–M11 outputs (the M11 self-test reproduces with `timing_rules="m11"`), statistical plan revisions 1–2,
  gate targets; dispatcher disabled.

## [M11] — 2026-12-04 — B1 bench readiness, activation safety, calibrated rejection (research only; model unchanged; nothing purchased)
### Added
- B1-min package with bench-only (B1-bench) vs wear (B1-wear) separation and pre-payment checklist (`research/m11/b1min_package.json`).
- PiEEG native-path record from source (pieeg-core 0.5.1) with 20 caveats tied to bench tests; software-licence registry and
  audit (`research/m11/software_licenses.json`, `test_m11_licenses.py`).
- Phantom-bench protocol v2 (4 configurations, T1–T14, BG13–BG18), battery-side capture tool (`bench/pieeg_capture/`), importer
  (`gesture_os/rt/pieeg_import.py`), runner (`tools/m11_bench_run.py`), simulated self-test (R0).
- Safety checklist addendum S11.1–S11.6; borrowing and reviewer pathways (no contacts named).
- Activation strategies A (sustained confirmation), B (two-stage), C (gesture + IMU) and D (hold control) in
  `gesture_os/rt/activation.py`; `InteractionManager(activation=...)`, `post_activation_quiet`; replay study
  (`tools/m11_activation_study.py`).
- Out-of-fold rejection calibration (`gesture_os/sensing/rejection.py`) and `RestEnergyGate`; study `tools/m11_rejection_study.py`.
- Calibration timing model (`calibration_time_s`, `label_calibration`) and feasibility study `tools/m11_calibration_feasibility.py`.
- E1 statistical plan revision 2 (`research/m11/e1_statistical_plan.json`); `gates_v2` revision-2 procedures (report `@3`).
- E1b activation protocol, go/no-go, M11 index (`docs/m11/`).
### Changed
- Layout JSONs: reference/bias `placement_status` (candidates only; reviewer decides, S11.4).
### Unchanged
- Hand model, fixtures, M8–M10 outputs and the M10 statistical plan (revision 1); M9 gate targets; dispatcher disabled.

## [M10] — 2026-12-04 — acquisition verification, safety-review preparation, E1a readiness (research only; model unchanged; nothing purchased)
### Added
- Transport-capability table with path-level evidence rule (`research/m10/transport_options.json`, `gesture_os/sensing/transport.py`):
  Cyton + Daisy NO-GO (125 Hz); PiEEG-16 native 2 kHz capture CANDIDATE; research-grade systems for borrow/RFQ.
- Cost comparison and staged alternatives (`research/m10/e1a_costs.json`, `tools/m10_costs.py`); vendor RFQ templates.
- Safety-review package: reviewer requirements, 10 areas / 22-item checklist, pre-wear verification plan; software wear gate
  (`gesture_os/sensing/safety_gate.py`) enforced by the recorder for `contact="body"`.
- Electrode layouts (`spec/emg_layouts/`, `gesture_os/rt/layout.py`): GRABMyo-comparable 12-ch primary, 16-ch experimental;
  software derivations (bipolar, CAR); placement validation.
- E1a bench protocol, PROPOSED bench gates and analysis (`gesture_os/rt/bench.py`, `tools/m10_bench_analysis.py`), validated on
  synthetic impaired sessions.
- Calibration study (`gesture_os/sensing/calibration.py`, `tools/m10_calibration_study.py`): dev-frozen selection, locked day-29
  and held-out-participant tests, negative transfer.
- E1 evaluator v2 (`gesture_os/sensing/gates_v2.py`, `research/m10/e1_statistical_plan.json`): explicit assumptions, A1 strata,
  registered observation plans, shadow vs actual actions, receiver-side safe-stop census.
- Interaction safeguards (`gesture_os/rt/safeguards.py`): posterior/margin/open-set rejection, IMU motion gate, quiet-before-
  activation, one-shot auto-disarm; held-out replay (`tools/m10_interaction_replay.py`).
### Changed
- Recorder `emg-session@2` (int32 raw counts + scale, per-sample sequence numbers, rx triples, `contact` field, placement
  validation, wear gate, validation before any write); reads `@1`.
- `ActionDispatcher(mode="enabled")` requires a human-signed, reviewed E1b gate record; shadow actions counted separately.
- `InteractionConfig` options `reject_label`, `activation_requires_quiet_s`, `auto_disarm_after_actions` (defaults = M9 behaviour).
### Unchanged
- Hand model, fixtures, M8/M9 outputs; M9 gate targets.

## [M9] — 2026-12-03 — sEMG + IMU rig design, gates, real-time core (research only; model unchanged; nothing purchased)
### Added
- GRABMyo benchmark audit (`tools/m9_grabmyo_audit.py`); E1 acceptance gates + evaluator (`gesture_os/sensing/gates.py`);
  data manifests + provenance checker (`spec/data_manifests/`, `gesture_os/data_provenance.py`); real-time core
  (`gesture_os/rt/`), live viewer, replay harness; hardware package `docs/m9/` (requirements, designs, safety/power, sync
  spec, protocols, architecture, gates, risks) and proposed BOM (`research/m9/bom.json`, `tools/m9_bom.py`); tests.
### Unchanged
- M8 outputs preserved; the audit reproduces them exactly.

## [M8] — 2026-11-24 — sensing architecture feasibility (research only; model unchanged)
### Added
- `research/m8/` evidence registry and assessment; `gesture_os/sensing/` (scoring, EMG baseline); tools
  `m8_sensing_scoring.py`, `m8_grabmyo_baseline.py`, `m8_ring_observability.py`; reports `m8-sensing-feasibility.md`,
  `m8-sensing-matrices.md`, `m8-grabmyo-baseline.md`, `m8-ring-observability.md`; datasets registered (GRABMyo used;
  Hyser, emg2pose, Kaifosh release, emg2qwerty, Ninapro, putEMG candidates); tests `test_m8_sensing.py`.

## [M6] — 2026-11-07 — provenance, splay calibration study, contact diagnostics revision 7, B002 bootstrap (canonical model unchanged)
Implements "M5 Review / M6 Authorization". Model 0.5.0 unchanged; opposition revision 7; Ec not promoted.
### Changed
- RGB-HJK adapter@3: neutral IDs (`observed_block_id`, `observed_repetition_id`), per-frame paper-literal alternative,
  owner status PROVISIONAL_INTERNAL_MAPPING, verified release relation (Processed = active Raw rows, 28,111/28,111),
  10-right-handed-participants caveat. All M5 result blocks regenerated and identical.
- Contact-v1 revision 7: pass/fail purely geometric; `geometric_feasibility` and `normal_compatibility` (applicability-flagged,
  never independent evidence) reported separately; revisions 6 and 5 reproducible; Python + TS parity.
### Added
- `tools/m6_splay_calibration.py`: S0–S3 neutral-splay calibration (LOSO, held-out repetitions, identifiability, noise
  sensitivity, BHaM B002 static comparison); report `m6-splay-calibration.md`.
- `tools/m6_bham_bootstrap.py`: trial-level bootstrap for B002 axes and CMC k; report `m6-bham-bootstrap.md`.
- `docs/reports/m6-bham-access.md` (multi-participant blocker evidence).
- Tests: revision-7 contact diagnostics (Python 2 new, TS parity extended), adapter@3 provenance; synthetic left/right mirror
  chirality test for the BHaM pipeline.
- **BHaM multi-participant study** (28 usable participants; token via environment secret, proxy-injected): two-cue hand-side
  decision (`m6_bham_handside.json`), pseudo-trials for tasks without TrialBounds, by-name marker mapping, optional IK, per-
  participant reports (`docs/reports/bham/`), aggregation with participant bootstrap (`tools/m6_bham_multi.py`,
  `docs/reports/m6-bham-multi.md`). Open: sign of k confounded with the detected side.

## [M5] — 2026-11-07 — real-data semantics, contact-v1 normal opposition, BHaM thumb axes, Phase-A tooling (canonical model unchanged)
Implements "M4 Review / M5 Authorization". Model 0.5.0 unchanged; opposition revision 6; Ec not promoted.
### Fixed (semantics)
- RGB-HJK adapter v2 (`rgbhjk-adapter@2`): values are publication §2.5 **3D included angles**, kept verbatim
  (`included_angle_3d_deg`) with original Trial_ID/Grasp_ID, landmark triplets, validity masks and uncertainty; comparison
  only in the measurement space; thumb CMC decomposition, MCP abduction and DIP are not inferred. Trial_ID/Grasp_ID: the
  publication's Table 5 wording conflicts with the recorded values (resolved by data, flagged); grasp names unresolved.
- M4 RGB-HJK outputs kept unchanged and marked `PRE_SEMANTIC_AUDIT` (frozen `rgbhjk_v1.py`, `tools/import_rgbhjk_m4.py`).
- M4 BHaM audit corrected: the missing markers are whole long-finger markers, not thumb markers; B002 recorded hand is the left
  hand; the filtered trajectories are rotated 180° relative to the originals.
### Changed
- Contact-v1 angular check = `contact-v1/normal-opposition@1` (owner definition; exact patch projections, potential-compatibility
  labelling off-patch); revision-5 `patch-centre-offset@1` kept as a diagnostic and pinned in `tools/m4_contact_migration.py`
  (stored M4 values reproduce 34/34). Python + TS, 41 parity cases (29 off-patch).
- Hand Lab Real data tab: observation-space view; optional, explicitly labelled conditional display.
### Added
- `tools/import_rgbhjk.py` (M5): semantics evidence, leakage audit, observation-space MCP investigation, held-out templates;
  reports `m5-rgbhjk-semantics.md`, `m5-rgbhjk.md`.
- `gesture_os/datasets/bham_thumb.py` + `tools/m5_bham_thumb.py`: marker-cluster rigid bodies with masks, functional hinge axes
  and SCoRE centres, CMC structure fits (K0/K/Free/FreeK), rotation-space hinge models (C/Beff/Eeff), dropout sensitivity,
  IK artefact screening; report `m5-bham-thumb.md` (participant B002).
- `gesture_os/capture.py` + `tools/process_capture.py` (Phase-A MediaPipe pipeline) and `docs/reports/m5-phase-a.md`.
- Tests: 6 RGB-HJK v2, 5 normal-opposition, 8 synthetic thumb-axis, 2 capture (Python); real-data browser test updated.

## [M4] — 2026-11-07 — unified contact geometry, effective thumb axes, first real-data integration (canonical model unchanged)
Implements "M3b Review and M4 Authorization". Model 0.5.0 unchanged; opposition revision 5.
### Changed
- **Active opposition geometry = `contact-v1`** (capsules + permitted contact patches, `gesture_os/opposition_contact.py`,
  TS `web/src/core/oppositionContact.ts`): checks contact_on_permitted_patches, surface_contact (exact permitted-bone gap),
  patch_alignment (placeholders 30/45/40° on a capsule-consistent definition), plus the geometry-independent checks.
  Constrained (SLSQP) and heuristic solvers run on the same geometry; whole-capsule gap, permitted-bone gap, exact patch gap
  and an APPROXIMATE sampled patch gap are reported separately.
- Pad/tip spheres retained verbatim as legacy `sphere-v0` (`evaluate_pinch(..., geometry="sphere-v0")`); historical tools pinned
  to it. All 47 opposition fixtures numerically unchanged; stored M3a solutions reproduced bit-for-bit.
- The SLSQP engine is shared (`opposition.two_phase_slsqp`); contact-v1 solves aim 1e-8 inside every constraint and take their
  feasible flag from the evaluation.
- Reference schema: frames may carry `derived_angles` (defined in `derived_angle_definitions`); external datasets may use
  hand = "unknown".
### Added
- `gesture_os/effective_axes.py` (`m4-effective-axis-v1`): effective hinge axes (tilt/inclination per MCP/IP hinge, optional
  axial coupling, CMC abduction zero, Ec x00 axis), exact legacy mapping, gauge and discrete-gauge handling, rank/condition
  reports; fitter variants `Bc_eff` / `Ec_eff`; `docs/effective-axis-spec.md`; `tools/m4_axis_identifiability.py`.
- `gesture_os/datasets/rgbhjk.py` + `tools/import_rgbhjk.py`: RGB-HJK (CC BY 4.0, R1) import, interior-angle observation
  model, per-frame canonical fits with data-only identifiability, reachability, leave-one-subject-out and held-out-repetition
  evaluation; Hand Lab **Real data** tab; `docs/reports/m4-rgbhjk.md`.
- `gesture_os/datasets/bham.py` + `docs/bham-audit.md` (BHaM structure, definitions, quality, licence, suitability).
- `spec/datasets.json` dataset registry; `docs/pilot-capture-instructions.md`; `tools/m4_contact_migration.py` +
  `docs/reports/m4-contact-migration.md`.
- Tests: 12 contact-v1, 16 effective-axis, 6 dataset-adapter (Python); 38 contact-v1 parity + 6 real-data (browser).

## [M3b] — 2026-11-07 — contact surfaces, IK fitting, reference-data readiness (canonical model unchanged)
Implements "M3a Review and M3b Authorization".
### Added
- `spec/contact_surfaces.json` + `gesture_os/contact.py` (`ContactSurface`, exact capsule contact, local patch coordinates, permitted
  patch pairs per pinch type, collisions excluding permitted contact, wrist-relative diagnostics, provenance "inferred");
  TS port `web/src/core/contact.ts`; Hand Lab **contact inspector**; 11 synthetic-geometry tests + 33 parity cases.
- `gesture_os/fitting.py`: IK / parameter identification (per-frame joints, root pose, segment-length scales, base offsets,
  α/β/γ/k_flex), separate loss terms, sparse least squares, multi-start, data-only identifiability, train/test split;
  8 parameter-recovery tests; `tools/identifiability_report.py`.
- `gesture_os/reference_schema.py` (`gesture-os/reference-session@1`, R0/R1/R2 evidence levels, consent and data minimisation)
  with a synthetic example and 7 tests; `docs/pilot-protocol.md`; `docs/reference-datasets.md` (licence comparison, no downloads).
- Versioned `WristConversion` for legacy v0.2 with ± deviation regression on both hands (original and converted fixtures).
- `tools/tip_ip_sensitivity.py` report; exact vector definitions of the angular placeholders (`docs/opposition-spec.md` §8).
### Fixed (on main before M3b)
- CI: v0.2 archive files hidden by the archive's own `.gitignore`; fixture checks now numeric (1e-9) instead of byte-exact.

## [M3a] — 2026-11-07 — corrected CMC axes, constrained solver, v0.2 archive (model 0.5.0 unchanged; opposition revision 4)
Implements "M2b Review / M3a Authorization". The canonical model file is unchanged.

### Added
- `legacy/v0.2/`: original v0.2 source archived verbatim with SHA-256 checksums; `gesture_os/legacy_v02.py` (versioned legacy
  FK in the current frame via the explicit reflection diag(1,1,−1)); overlay `L02`; `tools/gen_legacy_fixtures.py` (runs the
  archive in an isolated process); 123 regression tests. Findings: thumb q00/q01 meanings swapped relative to current;
  legacy wrist deviation sign handedness-dependent.
- Axis-corrected thumb construction (`gesture_os/thumb_variants.py`, `docs/cmc-axes-spec.md`) and variants `Bc`, `Ec`;
  finite-difference CMC semantic tests and report.
- Constrained solver `solve_pinch_constrained` (SciPy SLSQP, two-phase, explicit inequality constraints, violations reported
  separately, exact evaluation counts); `tools/solver_comparison.py` with provably unreachable cases.
- Per-pinch-type provisional contact thresholds (`checks_by_pinch_type`), `pad_scale`, separate thumb MCP/IP lower bounds.
- `tools/m3a_study.py`, `tools/fd_sign_report.py`, `tools/build_m3a_variants.py`; `docs/candidate-model-Ec.md`; validation
  proposal (`docs/validation-plan.md` §4b); spread-convention regression for all fingers, both hands, neutral and splayed.
- Browser Opposition tab now shows the M3a study.

### Dependencies
- SciPy (Python) for the constrained solver.

## [0.5.0] — 2026-11-07 — M2b: legacy abduction convention, opposition revision 3, matched B/E study
Implements "M2 Review / M2b Engineering Directives". Canonical DOF count and joint order unchanged.

### Changed (BREAKING semantics for index/middle MCP abduction)
- Stored MCP abduction (q05/q09/q13/q17) is the legacy v0.2 signed rotation: positive = toward the little finger for every
  long finger (`joint_conventions.mcp_abd = "signed_ulnar_positive"`). Model ≤ 0.4.x stored "away from the middle finger".
  Spread preset values for index/middle were negated accordingly (same geometry). Old files are detected by model version
  and must be converted explicitly (`gesture_os.conventions.convert_sequence`); evaluation and the browser refuse them.
- Opposition revision 3 (`spec/opposition.json` schema @2): three pinch types (pulp, tip, lateral), local pad frames,
  curl = Σ positive MCP/PIP/DIP flexion, geometric sideways tilt, per-joint limit diagnostics against the solver bounds,
  collisions for all moving chains, renamed outputs (`surface_separation_m`, `normal_mismatch_rad`, `checks`,
  `passes_provisional_checks`).
- Shared optimizer engine `coordinate_descent` with seeds, evaluation caps and termination reasons.

### Added
- `gesture_os/conventions.py`: `finger_spread`, `signed_from_spread`, `sequence_convention`, `convert_sequence`; sequences carry
  `joint_conventions`.
- Exploratory thumb MCP/IP bounds and lower-bound sensitivity; CMC perturbation; R0/R1/R2 relaxation.
- `tools/solver_benchmark.py` (landmark IK recovery and planted-pinch feasibility), `tools/m2b_study.py`; M2 scripts archived in
  `tools/archive_m2/`.
- Docs: `docs/opposition-spec.md`, `docs/validation-plan.md`, M2b reports and handoff.
- Browser Opposition tab rebuilt for the M2b study (conditions, B/E, best/median/worst, live checks under the same condition).

## [0.4.1] — 2026-11-07 — M2: thumb opposition study, metric naming, legacy splay
Implements "M1 Architecture Review and M2 Directives" (ChatGPT). Canonical 20-DOF ordering unchanged.

### Changed
- Finger rest directions restored to the verified legacy `natural_splay_rad` values (−0.100 / −0.025 / +0.040 / +0.120 rad).
- `gos-bench-1-proposed-v1` → **`gos-bench-1-v1`** (approved). Report identifiers: `mpjpe_root_relative_mm` (primary),
  `mpjpe_rigid_aligned_mm` (new diagnostic, no scale), `pa_mpjpe_similarity_mm` (renamed diagnostic, with scale); other v1
  length fields now `_mm`. Sequences declaring different model ids are rejected as frame-incompatible.
- FK results carry explicit `chirality` (`right-handed` / `left-handed-reflected`).
- FK caches each chain's constant rest basis (bit-identical results, ~2× faster).

### Added
- General rotation entries (offset + coupled terms) in both interpreters; experimental variant overlays (`spec/variants/`).
- Variants A–D (+ exploratory E) for the thumb opposition study; pinch-quality metrics (`gesture_os/opposition.py`,
  `web/src/core/opposition.ts`): pad gap, pad opposition/facing angles, curl/hook, capsule self-intersection,
  visualization-bound margin, contact sensitivity; provisional rubric (`spec/opposition.json`).
- `python/tools/thumb_study.py`, `web/samples/opposition_study.json`, `docs/reports/m2-thumb-opposition.md`.
- Browser **Opposition** tab: variant/finger selection, solved postures, live rubric, pad-normal markers, comparison table.
- `legacy/README.md` (archive location for the v0.2 source; ZIP pending).
- Regression tests: legacy splay, thumb MCP radial+distal of CMC at zero pose, thumb flexion/abduction meaning on both hands,
  rigid vs similarity alignment, missing wrist reference, too few points to align, variant parity, opposition-metric parity.
  Python 84 → 115 tests; browser 88 → 151.
- Diagnostics: `python/tools/thumb_length_diagnostic.py` (thumb length ×1.15/×1.30, thumb hyperextension), `docs/reports/m2-summary.md`.

### Fixed
- Segment-distance routine returned NaN for degenerate (point) segments (Python and TS).

## [0.4.0] — 2026-11-07 — M1: GOS-Hand-1 baseline migration
Implements "Architecture Clarifications for Claude Code M0" (ChatGPT). Status of each item: `docs/DECISIONS.md`.

### Changed (breaking for array-ordered joint data; name-keyed JSON unaffected)
- Joint order now matches the approved legacy IDs q00–q19 / w00–w01: thumb CMC abduction is index 0, CMC flexion index 1.
- Geometry: legacy v0.2 segment lengths and coordinate-converted base positions; legacy thumb neutral direction.
- Thumb CMC axes corrected (PROPOSED): flexion about the palm normal (in-plane, ulnar), abduction about d × Z (palmar).
  Thumb MCP/IP flexion now parallel to CMC flexion (PROPOSED, from reachability study).
- Wrist order (PROPOSED): R = Rz(−radial_dev) · Rx(flexion), previously Rx · Rz.
- Left-hand frames are reported as explicit reflections (det −1) instead of conjugated rotations.
- Ring frame renamed `R`, no longer hard-coded to the index finger; only produced for an explicit hypothetical mount.
- Presets re-solved for the new thumb; Pinch is geometric contact only (documented as non-natural posture).

### Added
- `visualization_bounds` (legacy slider limits, UI only) and `anatomical_bounds` (null = UNDECIDED) per joint.
- Proposed GOS-Bench-1 metrics `gos-bench-1-proposed-v1` alongside the unchanged `gos-handlab-legacy-v0`: MPJPE over
  landmarks 1–20 (frame → session; participant-macro via `evaluate_benchmark`), pooled, median and P95, PCK@5/10/20/25
  (conditional and end-to-end), PCK-AUC 0–50 mm, landmark and joint coverage, per-finger fingertip error, PA-MPJPE
  (diagnostic), bone-length consistency, thumb opposition error.
- `participant_id` and `session_id` on pose sequences.
- Browser: legacy q-IDs on sliders, bounds disclaimer, hypothetical ring-mount selector, chirality display,
  v1 / legacy / diagnostic metric panels.
- Docs: `docs/DECISIONS.md`, `docs/reports/m1-thumb-opposition.md`, rewritten `docs/kinematics.md`.
- Tests: Python 48 → 84; browser 80 → 88 (incl. v1 metric parity on every numeric field).

## [0.3.0] — 2026-11-07
First persistent-repository version. **Reconstructed, not migrated**: the v0.2 Hand Lab ZIP was not
available, so everything below was re-implemented from the written v0.2 feature description.

### Added
- `spec/hand_model.json`: a single data-driven kinematic specification shared by Python and TypeScript
  (joint order, limits, rotation conventions, chains, segment lengths, landmark indexing, presets, ring mount).
- Python SDK `gesture_os`: forward kinematics with explicit forearm/palm/finger/ring frames, handedness mirroring,
  calibration (uniform scale and per-chain segment-length override), root pose; canonical JSON schemas
  (`pose-sequence@1`, `pose-comparison@1`) with provenance and per-joint status and uncertainty; metrics (joint MAE, MPJPE,
  fingertip error); synthetic sequence generator; dataset adapter interface (canonical JSON, MediaPipe landmarks).
- Fixture generator producing FK parity fixtures (71 cases), metric fixtures and the synthetic sample dataset.
- Browser Hand Lab (Vite/React/TS/Three.js): 3D skeleton with orbit/pan/zoom, world axes, palm, ring and joint frames,
  landmark indices and labels, trajectories, left/right/both hands, 20 + 2 joint controls with numeric values (deg/rad),
  presets (Open, Fist, Point, Pinch, Spread), Neutral and Reset, dataset explorer (load, step, play/pause, speed, scrub),
  reference-vs-prediction overlay, per-frame and pooled metrics with sparkline, provenance and validity display,
  JSON export (pose, landmarks, evaluation, dataset).
- Tests: 48 pytest (geometry/conventions incl. thumb opposition reachability, mirroring, wrist transform, missing data,
  metrics, schema, fixture freshness) and 80 vitest (FK parity, metric parity, schema, conventions).
- CI workflow, CLAUDE.md, ROADMAP.md, REQUIREMENTS.md, docs/kinematics.md.

### Not carried over from v0.2 (yet)
- Python desktop 3D viewer: replaced by the browser Hand Lab.
- Any v0.2-specific geometry values, dataset formats or the reported "24 tests": unverifiable without the original source.
