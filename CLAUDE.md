# Gesture OS — engineering notes for Claude Code

Gesture OS is a research-first wearable HCI system (wristband + optional smart ring) aimed at
five-finger hand-pose reconstruction and deliberate gesture control. **Current phase: software only.**
No sensing architecture or hardware has been selected. Do not select components or train sensor models.

Roles: the user + ChatGPT own product/requirements/architecture decisions; Claude Code implements,
tests, documents, and reports with an engineering handoff (format in `docs/HANDOFF_TEMPLATE.md`).

## Repository map
| Path | What |
|---|---|
| `spec/hand_model.json` | **Single source of truth** for the kinematic model: joint order, limits, landmark indices, chains, segment lengths, rotation conventions, presets. Both implementations interpret it. |
| `spec/fixtures/` | Generated parity + metric fixtures (from Python). Never hand-edit. |
| `python/gesture_os/` | Python research SDK = **computational reference** (kinematics, schema, metrics, synthetic data, adapters). |
| `python/tests/` | pytest suite incl. geometry/convention validation and fixture freshness. |
| `python/tools/gen_fixtures.py` | Regenerates fixtures + `web/samples/*.json`. `--check` fails if stale. |
| `web/` | Browser Hand Lab (Vite + React + TypeScript + Three.js). `web/src/core` = TS port of the model; `web/src/ui` = rendering/UI only. |
| `web/tests/` | vitest: FK parity vs Python fixtures, metric parity, schema validation, conventions. |
| `docs/` | Kinematic spec, decision register, handoffs, reports. |
| `spec/variants/`, `spec/opposition.json` | Experimental thumb variants (M2) and opposition-study parameters. |
| `python/tools/m2b_study.py` | Matched B/E opposition study (writes `web/samples/opposition_study.json`, report). Slow (~30 min, 4 cores). |
| `python/tools/solver_benchmark.py` | Solver verification on known-reachable targets. |
| `docs/opposition-spec.md` | Exact opposition definitions (revision 3) and thumb axis tables. |
| `legacy/v0.2/` | Original v0.2 source, archived verbatim (checksums verified by tests). Never import it; `tools/gen_legacy_fixtures.py` runs it in a subprocess. Regression: `gesture_os/legacy_v02.py`, overlay `L02`. |
| `docs/cmc-axes-spec.md`, `docs/candidate-model-Ec.md` | Corrected thumb CMC construction (Bc/Ec) and the experimental candidate spec (not promoted). |
| `python/tools/m3a_study.py`, `solver_comparison.py` | M3a constrained-solver study and solver comparison. |
| `spec/contact_surfaces.json`, `gesture_os/contact.py` | Contact patches and contact-location evaluation (inferred, never measured). |
| `gesture_os/fitting.py`, `gesture_os/reference_schema.py` | IK/parameter fitting to external observations; reference-session schema (R0/R1/R2). |
| `docs/pilot-protocol.md`, `docs/reference-datasets.md` | Reference-data collection plan and dataset licence comparison. |
| `gesture_os/opposition_contact.py`, `web/src/core/oppositionContact.ts` | ACTIVE opposition geometry `contact-v1` (capsules + patches, revision 7: purely geometric pass/fail, normal compatibility = diagnostic); `sphere-v0` = legacy (`geometry="sphere-v0"`). |
| `gesture_os/effective_axes.py`, `docs/effective-axis-spec.md` | Effective (observable) thumb hinge axes; exact legacy α/β/γ mapping; gauges. Fitter variants `Bc_eff`/`Ec_eff`. |
| `gesture_os/datasets/`, `spec/datasets.json`, `docs/dataset-registry.md` | External dataset adapters (RGB-HJK R1, BHaM) and the dataset/licence/lineage registry. Raw data never committed. |
| `python/tools/import_rgbhjk.py` (adapter@3), `import_rgbhjk_m4.py` (historical, PRE_SEMANTIC_AUDIT), `m4_contact_migration.py`, `m4_axis_identifiability.py` | RGB-HJK import/semantics/evaluation, contact migration (pinned to revision 5), axis identifiability. |
| `gesture_os/datasets/bham_thumb.py`, `python/tools/m5_bham_thumb.py` | Marker-cluster functional thumb axes/centres, CMC coupling, rotation-space model comparison (BHaM). |
| `gesture_os/capture.py`, `python/tools/process_capture.py` | Phase-A single-camera MediaPipe capture → reference session (R1). |
| `python/tools/m6_splay_calibration.py`, `m6_bham_bootstrap.py` | Neutral-splay calibration study (S0–S3); trial-level bootstrap for BHaM thumb axes and CMC k. |
| `research/m8/`, `gesture_os/sensing/`, `python/tools/m8_*.py` | M8 sensing feasibility: evidence registry (verification level + claim type per claim), assessment/scoring with sensitivity, GRABMyo baseline, ring observability. Research only — no component selection. |
| `docs/m9/`, `gesture_os/rt/`, `gesture_os/sensing/gates.py`, `gesture_os/data_provenance.py`, `spec/data_manifests/`, `research/m9/` | M9 E1 rig design package (nothing purchased), real-time core (dispatcher DISABLED by default; recordings never in the repo), acceptance-gate evaluator (interval-based), research/product data manifests. |
| `docs/m10/`, `research/m10/`, `spec/emg_layouts/`, `gesture_os/rt/{layout,bench,safeguards}.py`, `gesture_os/sensing/{transport,safety_gate,calibration,gates_v2}.py`, `python/tools/m10_*.py` | M10 acquisition verification (transport evidence table, costs/RFQs), safety-review package + software wear gate, layouts + recorder `emg-session@2`, bench protocol/analysis, calibration study, E1 evaluator v2, interaction safeguards. Nothing purchased; dispatcher `enabled` needs a reviewed E1b gate. |
| `docs/m11/`, `research/m11/`, `bench/pieeg_capture/`, `gesture_os/rt/{activation,pieeg_import}.py`, `gesture_os/sensing/rejection.py`, `python/tools/m11_*.py` | M11 B1 bench readiness (B1-bench vs B1-wear package, PiEEG native-path caveats, licence registry, phantom-bench protocol v2 + capture tool, simulated self-test), activation strategies A–D, out-of-fold rejection + rest gate, calibration timing/feasibility, E1 statistics revision 2, go/no-go. Nothing purchased; B1 CANDIDATE; body contact and external commands NO-GO; REF/BIAS UNDECIDED. |
| `docs/m11b/`, `research/m11b/`, `gesture_os/rt/{skew,release}.py`, `python/tools/m11b_*.py` | M11b: two-level inter-chip timing (BG7 report-only, BG7b corrected residual ≤ 50 µs PROVISIONAL, BG14a–f), unknown-gesture study (background class, open-set, combined D1/D2; not solved), release-latency decomposition + stop-only fast release detector (A6 NOT DEMONSTRATED), EXTENDED_CALIBRATION + lower-bound recognition rule + default-deny shadow mode, E1 statistics revision 3, final purchase request (NTE 1,600 USD). Nothing purchased; external commands and body contact NO-GO. |
| `docs/m12/`, `research/m12/`, `gesture_os/rt/sync.py`, `gesture_os/sensing/hgates.py`, `python/tools/m12_*.py` | M12 acquisition preparation: H0 procurement status (requests DRAFT until the owner sends), H0–H4 gate sequence, inter-chip sync prerequisite (8-step timing sequence, sync verdicts, LA0, channel-scope labels, fallbacks F1–F5), safety addendum S12, E1 statistics revision 4 (report `@5`), session-separability gate, stored-result re-reading, PROPOSED clutch redesign. Nothing purchased; no equipment used; external actions NO-GO. |
| `docs/m13/`, `research/m13/`, `gesture_os/rt/bounded.py`, `python/tools/m13_outreach.py` | M13 outreach readiness: outreach record DRAFT/SENT/REPLIED/VERIFIED with evidence (`hgates.validate_outreach`, confirmed cost only from VERIFIED quotes), send-ready R1–R4 (clock topology, test points), C1 bounded discrete steps (`C1Guard`, dispatcher `require_bounded`), E1 statistics revision 5 (report `@6`) + DRAFT protocols, per-restart correction evaluator (`sync.per_restart_assessment`, proposal only). Nothing sent, purchased or measured; not physical validation. |
| `docs/m14/`, `gesture_os/rt/{decision,e1b_gate}.py`, `python/tests/test_m14_layering.py` | M14 strategy: vision + smallest V1 (hypothesis), ADR-001 platform interfaces (six layers mapped to existing code; deferred Q1/S1/S2/P1/M1), product generations G0–G5 (no dates), research directions RD1–RD5 (= directive R1–R5), product experiments A–C (specifications), business strategy ([V]/[H]/[S]), physical milestone H0 → H1, send-ready outreach `outreach.md` (supersedes `docs/m13/requests.md`). Nothing sent, purchased or measured. |
| `docs/m14a/`, `gesture_os/rt/{continuity,supervisor}.py` | M14a audit fixes (software only, not a physical milestone): fail-closed acquisition (`ContinuityMonitor`, `LIVE_POLICY`, invalid `WindowDecision`s, recovery interval), host-clock `Supervisor` (acquisition/decoder freeze, receiver/STOP-ack timeout, kill switch, no automatic reactivation), final C1 action boundary in `ActionDispatcher` bound to the reviewed configuration (`c1_config_fingerprint`), APPROXIMATE labels on clustered intervals (report `@7`), PR integration strategy. |
| `REQUIREMENTS.md` | Index of approved requirement IDs (I01–I08, NF01–NF18, GOS-Hand-1, GOS-Bench-1, SR01–SR12). Detailed text lives with the user; do not invent it. |

## Commands
```bash
# Python reference
cd python && pip install -e '.[dev]'     # or: pip install numpy scipy pytest
python -m pytest -q                      # all Python tests
python tools/gen_fixtures.py             # regenerate fixtures after ANY model/metric change
python tools/gen_fixtures.py --check     # verify fixtures are fresh
python tools/m2b_study.py [--quick]      # M2b opposition study (then re-run gen_fixtures.py)
python tools/solver_benchmark.py         # solver verification (M2b)
python tools/m3a_study.py [--quick]      # M3a Bc/Ec constrained study (~35 min)
python tools/solver_comparison.py        # heuristic vs constrained, reachable + unreachable
python tools/gen_legacy_fixtures.py      # re-capture archived v0.2 outputs (--check in tests)
python tools/m4_contact_migration.py     # sphere-v0 -> contact-v1 migration (~10 min, 4 cores)
python tools/m4_axis_identifiability.py  # effective-axis identifiability report
python tools/import_rgbhjk.py --root <RGB-HJK dataset dir>   # needs openpyxl + the Kaggle files (not in repo)
python tools/m10_transport.py && python tools/m10_costs.py   # M10 transport table + cost comparison
python tools/m10_bench_analysis.py --synthetic               # bench analysis self-test (or --session <emg-session@2 dir>)
python tools/m10_calibration_study.py --root <GRABMyo P1-10> --heldout-root <P11-20> [--cache-dir D]   # frozen dev selection
python tools/m10_interaction_replay.py --root <P1-10> --heldout-root <P11-20> --nonvocab-root <gestures 2,5,7,13,14> [--cache-dir D]
python tools/m11_bench_run.py selftest                       # R0 phantom-bench self-test (plan / import / import-csv / analyze for real captures)
python tools/m11_activation_study.py --root <P1-10> --heldout-root <P11-20> --nonvocab-root <non-vocab> [--cache-dir D]   # frozen selection; --report-only
python tools/m11_rejection_study.py --root <P1-10> --heldout-root <P11-20> --nonvocab-root <non-vocab> [--cache-dir D]
python tools/m11_calibration_feasibility.py --root <P1-10> --heldout-root <P11-20> [--cache-dir D]
python tools/m11_bench_run.py timing-selftest                # M11b inter-chip timing self-test (timing --manifest runs.json for real runs)
python tools/m11b_unknown_study.py --root <P1-10> --heldout-root <P11-20> --unknown-root <M11b download> [--cache-dir D]   # frozen dev selection
python tools/m11b_release_latency.py --root <P1-10> --heldout-root <P11-20>   # reuses the frozen detector selection; --report-only
python tools/m11b_redonning_calibration.py --root <P1-10> --heldout-root <P11-20> [--cache-dir D]   # or --report-only
python tools/m12_timing_sequence.py selftest                 # M12 sync/timing sequence self-test (R0); requirements | run --manifest runs.json
python tools/m12_stored_evaluation.py                        # stored M11b release/unknown outputs vs revision-4 gates
python tools/m13_outreach.py status                          # M13 outreach states, open H0 items, confirmed cost; hash <file> | record <req> SENT|REPLIED|VERIFIED ...

# Browser Hand Lab
cd web && npm install
npm run dev            # http://localhost:5173
npm test               # vitest (parity + unit)
npm run typecheck
npm run build          # static site in web/dist
npm run build:artifact # single-file web/dist-single/artifact.html for Claude Artifact preview
```
CI (`.github/workflows/ci.yml`) runs pytest, the fixture check, typecheck, vitest and build on every push/PR.

## Non-negotiable conventions
- Units: metres, radians, nanoseconds everywhere (display may convert to mm/deg only at the UI edge).
- Palm frame: origin at WRIST (landmark 0), +X radial (toward that hand's thumb), +Y distal, +Z palmar.
  Left hand = explicit reflection `diag(-1,1,1)` of the canonical right hand (never presented as a rotation;
  left-hand frames have det −1). Joint angles are handedness-independent.
- Joint order = approved legacy IDs q00–q19, w00–w01 (thumb CMC abduction is q00).
- Finger flexion > 0 rotates toward +Z (palmar). Stored finger MCP abduction (q05/q09/q13/q17) is the LEGACY signed rotation:
  > 0 = toward the little finger for EVERY finger (model ≥ 0.5.0). Anatomical outward spread is derived only via
  `gesture_os.conventions.finger_spread`. Never invert stored data silently; convert old files with `convert_sequence`.
- Thumb: CMC flexion → little-finger side, CMC abduction → palmar (approved conceptually, axes uncalibrated);
  MCP/IP hinge axes provisional (not anatomically approved). Wrist (approved software convention): R = Rz(−dev)·Rx(flex).
- Never convert left-hand (reflected, det −1) frames to quaternions or compose them as SE(3) rotations.
- Thumb candidates must use the corrected CMC construction (`gesture_os/thumb_variants.py`): CMC flexion about the palm
  normal, abduction about the in-plane perpendicular axis, offsets/pronation AFTER the CMC rotations (FD-tested).
- Experimental model variants live in `spec/variants/*.json` (overlays). They may add joints only AFTER w01
  (ids `x00…`); the canonical 20-DOF order, datasets and results never change. Load with `load_spec(variant=...)`.
- `visualization_bounds` are UI-only; `anatomical_bounds` are UNDECIDED (null). Never clamp in FK or evaluation.
- No ring frame unless a hypothetical mount is passed explicitly (ring placement is UNDECIDED).
- Metrics are versioned: never change `gos-handlab-legacy-v0`. `gos-bench-1-v1` is approved; its report fields
  ending in `_mm` are millimetres (internal computation in metres). Aligned MPJPEs are diagnostics only.
- Check `docs/DECISIONS.md` before changing anything marked PROPOSED, LEGACY or UNDECIDED.
- Landmarks use MediaPipe 21-point indexing.
- Missing data (`null`) is never substituted: FK marks all distal landmarks invalid; metrics exclude and count them.
- The renderer is sensor-agnostic: it only draws canonical FK output. No EMG/acoustic/etc. assumptions in `web/src/ui`.
- Synthetic data must be labelled `provenance.kind = "synthetic"`; never present synthetic errors as sensing accuracy.
- Evidence levels: R0 synthetic (software correctness only), R1 real video/estimators (qualitative), R2 calibrated measurements
  (quantitative). Model-inferred contact is never R2 evidence. Fit models to observations, never to the opposition score.
- Opposition pass/fail uses `contact-v1` only (revision 7: purely geometric; `normal_compatibility` is an applicability-flagged
  diagnostic, never proof of contact). Historical tools pin `geometry="sphere-v0"` or the revision-5/6 metric; never change
  historical values.
- New experimental thumb variants use the effective-axis representation; participant fits (e.g. BHaM B002) are never global defaults.
- Credentials only via environment secrets / the secure credential form — never from chat text or images.
- RGB-HJK values are 3D INCLUDED angles (publication §2.5): compare only in that measurement space; never equate an MCP or CMC
  included angle with a single joint DOF; keep original values and IDs verbatim.
- Never fit or report independent β and γ (or α without an anchoring pose): fit effective axes, report rank/condition/std.
- External data: register it in `spec/datasets.json` (source, DOI, version, licence, lineage, dependent outputs) before use;
  observed estimator angles go to `derived_angles`, never `joint_angles`; unobserved joints stay null; assumptions are labelled.
  Non-commercial datasets never feed product assets. Raw dataset files are never committed (attributed test subsets only).
- Body-contact recordings (`contact="body"`) require `safety_gate.wear_permitted` (human-signed independent review + owner authorization);
  never fabricate or pre-fill a sign-off. External actions require a reviewed E1b gate record (`safeguards.e1b_permitted`).
- Inter-chip timing: never infer simultaneous sampling from read order; correct a constant skew only after an independent
  per-rate calibration (BG14b); BG7 raw offset is report-only, BG7b/BG14 decide. Post-re-donning recognition passes only via
  the lower confidence bound (`recognition_status`); after every calibration the session starts in shadow mode.
- Hardware gates run H0 → H4 in order (`hgates.sequence_status`); a bench pass never opens H2; requests stay DRAFT until the owner records them as sent. Inter-chip correction only when `sync_assessment` says SYNCHRONIZED and LA0 passed; raw timing is always kept. Every bench result carries a channel-scope label; REDUCED_SCOPE_8CH never counts towards 12/16 channels. PiEEG-16 patient isolation is assessed by the independent reviewer (S12.1); acquisition tests are not human-use approval.
- E1 under statistics revision 4: A1 pooled claim with registered posture weights (supports only the tested mixture); subgroups frozen in the registered plan; P2 target 90 % never changed; U1 is screening only (never sufficient for external actions, not credited below 95 % intended success); premature stops never reduced by delaying release; continuous control only with a separable release detector (`require_release_detector`), never the classifier path as a fallback.
- Outreach (M13): never mark a request SENT, REPLIED or VERIFIED without it having happened and evidence recorded (saved-copy SHA-256 kept
  outside the repo, or a dated owner statement); engineering never contacts anyone. Cost counts only from VERIFIED itemized quotes; 1,600 USD
  is a proposed ceiling, not authorized expenditure. No logic analyser before test-point access is confirmed.
- Interaction (M13): C1 bounded discrete steps are the E1b research default (one bounded action per activation, `C1_ALLOWED` caps,
  rate limits, default-deny, audit log, dispatcher `require_bounded`); C1 never enables external actions. No automatic resume after an
  uncertain release (C3). A per-restart timing correction is only ever proposed (`per_restart_assessment`), never applied automatically;
  no board clock wiring change without a separate reviewed decision. E1 statistics revision 5 governs new plans (revision 4 unchanged).
- Layering (M14, ADR-001): the interaction layer (`rt.decision`, `rt.interaction`, `rt.bounded`, `rt.actions`, `rt.activation`,
  `rt.e1b_gate`, `rt.supervisor`) never imports sensor-specific modules (pipeline, continuity, sources, sync, skew, layout, recorder, EMG feature/decoder code,
  kinematics); enforced by `test_m14_layering.py`. New sensors and models plug in below `WindowDecision`; never claim hardware or
  trained models upgrade without redesign. Research directions are RD1–RD5 (R1–R4 = outreach, R0–R2 = evidence levels).
- Fail closed (M14a): live acquisition uses `continuity.LIVE_POLICY` (unknown quality is invalid); missing, repeated, late or
  discontinuous samples are never interpolated into decisions; invalid `WindowDecision`s (`valid=False`) never confirm, start or
  complete anything and disarm whatever is active. Live sessions run through `rt.supervisor.Supervisor` (host monotonic deadlines;
  latched faults only cleared by `operator_reset`); no fault ever re-arms. `ActionDispatcher('enabled')` requires the C1 boundary
  (`c1_policy` + `interaction_config`) and a gate whose `scope.interaction_config_sha256` equals `c1_config_fingerprint`. Software
  tests never demonstrate physical safe-stop timing. Revision-5 clustered intervals are APPROXIMATE (report `@7`) until a
  pre-registered coverage study (`docs/m14a/clustered-intervals.md`) supports them.
- M14a review: live pipelines are built only as `Pipeline(..., live=True, events=recorder.event)` (forces `LIVE_POLICY`, faults go
  to `events.jsonl` with evidence source/references/timestamps); `REPLAY_POLICY` is for historical replay only; the Supervisor
  latches on decisions whose `acquisition != "live"`. Every command leaves through `Supervisor._send` (no manual registration);
  with a `receiver_id`, actions/starts/STOPs need `acknowledge(token, receiver_id, outcome)` from the receiver — transport
  acceptance is not confirmation, and a missing STOP acknowledgement is "stop unconfirmed", never proof of stopping. C0 continuous
  control stays disabled (needs a receiver-enforced lease or independent safe-stop). The E1b checker is an administrative gate,
  not proof of a human signature. Supervisor deadlines are PROVISIONAL. `emg-session@3` is deferred.
- Product-track data and checkpoints must pass `gesture_os.data_provenance.check_manifests`. Never connect improvised,
  unisolated electronics to the body; body-side rig electronics are battery-only until a safety review signs off (docs/m9/safety-power.md).

## Changing the model
1. Edit `spec/hand_model.json` (and Python/TS interpreters only if the *structure* changes — keep them line-for-line equivalent).
2. `python tools/gen_fixtures.py` → `pytest` → `npm test`. Parity tolerance is 1e-9 m.
3. Bump `model_version`, add a CHANGELOG entry, note any requirement impact.

## Working rules
- Inspect before modifying; add tests for new behaviour; run both test suites; report real results only.
- Flag any conflict with approved requirements explicitly instead of resolving it silently.
- Commit with clear messages; push to `main` only when authorised (default: feature branch + PR).

## Current priorities
See `ROADMAP.md` (product generations G0–G5 + milestones) and the latest handoff in `docs/handoffs/`. M14 priority: physical execution (owner sends R1–R4; H0 → H1). Blockers: no measured reference data (validation plan),
uncalibrated thumb axes/coupling, anatomical ROM undecided. Do not promote variant Ec (criteria in docs/candidate-model-Ec.md).
