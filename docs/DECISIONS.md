# Decision register

Status values: **APPROVED** (by owner/ChatGPT), **PROPOSED** (implemented provisionally, needs approval),
**UNDECIDED** (not implemented or kept null), **LEGACY** (carried over from v0.2 for compatibility, not approved as anatomy).
Sources: "Architecture Clarifications for Claude Code M0", "M1 Architecture Review and M2 Directives" and
"M2 Review / M2b Engineering Directives" and "M2b Review / M3a Authorization" and "M3a Review and M3b Authorization" (ChatGPT, 2026-11-07).

| Topic | Status | Implementation (model 0.4.0) |
|---|---|---|
| 21 MediaPipe landmarks | APPROVED | `spec.landmarks` |
| 20 finger + 2 wrist DOFs, order q00–q19, w00–w01 | APPROVED (M1 review) | `spec.joints[].legacy_id`; thumb order: CMC abd (q00), CMC flex (q01), MCP (q02), IP (q03) |
| Wrist / palm / ring / world frame separation | APPROVED | `spec.frames` |
| Browser lab as maintained UI; Python stays numerical reference | APPROVED | `web/`, `python/` |
| Segment lengths | APPROVED AS LEGACY ONLY (uncalibrated) | `spec.chains[].links[].length` |
| MCP / CMC base positions | APPROVED AS LEGACY ONLY | `spec.chains[].base_position` |
| Finger natural splay | LEGACY, verified from v0.2 source (index −0.100, middle −0.025, ring +0.040, little +0.120 rad) | `spec.chains[].rest_y`, `legacy_natural_splay_rad` (0.4.1) |
| Visualization slider bounds | LEGACY | `joints[].visualization_bounds` (UI only) |
| Anatomical ROM | UNDECIDED | `joints[].anatomical_bounds = null`; never substituted, never used in evaluation |
| Wrist-origin, +X radial, +Y distal, +Z palmar | CONDITIONALLY APPROVED (anatomical convention; explicit chirality) | `spec.frames.palm`, FK `chirality` field |
| Thumb CMC movement definitions (flex → little-finger side, abd → out of palm plane) | APPROVED CONCEPTUALLY; exact axes uncalibrated | thumb link 0 rotations |
| Thumb MCP/IP hinge axes (parallel to CMC flexion) | NOT ANATOMICALLY APPROVED; may remain provisional | thumb links 1–2; M2 study sweeps hinge tilt (variant B) |
| Thumb MCP abduction (21-DOF), coupled CMC pronation | AUTHORISED AS EXPERIMENTAL VARIANTS only | `spec/variants/C,D.json`; canonical 20-DOF unchanged |
| Wrist R = Rz(−radial_dev) · Rx(flexion) | APPROVED AS SOFTWARE CONVENTION | `spec.wrist` |
| Pronation/supination | APPROVED SEPARATION: forearm rotation / wristband orientation, not a wrist DOF | not modelled yet |
| Left hand = explicit reflection, frames reported with det −1 | APPROVED requirement ("no reflection passed off as rotation") | `spec.handedness`; FK frames `R_root · M · R` |
| Ring wearing finger, origin, attachment | UNDECIDED | no ring frame unless a hypothetical mount is passed |
| `mpjpe_root_relative_mm`: wrist-relative, landmarks 1–20, no fit | APPROVED (primary) | `metrics.BENCH_V1 = gos-bench-1-v1` |
| Legacy pooled 21-landmark MPJPE | Preserved as versioned legacy | `metrics.LEGACY_V0` |
| `mpjpe_rigid_aligned_mm` (rotation + translation) | APPROVED AS OPTIONAL DIAGNOSTIC | v1 |
| `pa_mpjpe_similarity_mm` (rotation + translation + scale) | APPROVED AS OPTIONAL DIAGNOSTIC (renamed from "PA-MPJPE") | v1 |
| Coverage / invalid-frame rules | APPROVED | v1 |
| Benchmark report units: `_mm` fields in millimetres | Claude implementation choice following the requested identifiers; internal computation stays in metres | v1 |
| Browser-first UI, desktop viewer archived | APPROVED | `web/`; `legacy/` (archive pending ZIP) |
| Legacy MCP abduction sign | CONFIRMED by owner from v0.2 source: ulnar-positive for every long finger. Stored canonical q05/q09/q13/q17 = legacy signed rotation (model 0.5.0) | `spec.joint_conventions`, `gesture_os/conventions.py` |
| Semantic `finger_spread` (outward from middle ray) | APPROVED (M3a): index + radial, middle + radial / − ulnar, ring/little + ulnar; same table for both hands | `conventions.finger_spread` |
| Conversion of model ≤ 0.4 data | Explicit only (`convert_sequence`); evaluation and browser refuse mixed/old conventions | `conventions.py`, `schema.ts` |
| Opposition checks and radii | Revision 3: exact definitions in `docs/opposition-spec.md`. Curl EXPLORATORY; tilt UNDECIDED; contact threshold UNDECIDED; normal mismatch RETAINED metric; radii ILLUSTRATIVE; self-collision and limit diagnostics REQUIRED | `spec/opposition.json` |
| Thumb MCP/IP exploration bounds (−15…90°, −20…95°) and lower-bound sensitivity | AUTHORISED for exploratory IK only; not anatomical ROM | `opposition.solver_bounds` |
| CMC base-position perturbation (±5 mm; ±10 mm stress) | AUTHORISED as exploratory study; no accepted new position | `tools/m2b_study.py` |
| Non-target relaxation R0/R1/R2 | AUTHORISED | `opposition.base_pose`, `moving_joints` |
| B as canonical-compatible control, E as leading experimental candidate | DECIDED (not promoted to canonical) | `spec/variants/B.json`, `E.json` |
| B/E CMC axes change the meaning of CMC abduction (tip moves mostly proximally) | OPEN conflict with the conceptual CMC definitions | `docs/opposition-spec.md` §7 |
| Frame → session → participant → macro averaging; pooled secondary | APPROVED | `evaluate_sequences`, `evaluate_benchmark` |
| PCK@5/10/20/25 mm, PCK-AUC 0–50 mm | APPROVED AS DIAGNOSTICS (no thresholds) | v1 |
| Fingertip ≤ 25 mm, joint MAE ≤ 15°, finger ID ≥ 95 % | Existing targets (from GOS-Bench-1) | reported only; no pass/fail logic yet |
| v0.2 source | ARCHIVED verbatim (`legacy/v0.2/`, SHA-256 recorded); regression via explicit reflection diag(1,1,−1) | `legacy/README.md`, `gesture_os/legacy_v02.py` |
| Legacy wrist deviation | v0.2 +dev = ulnar (right) / radial (left); current + = radial for both hands. Conversion is handedness-aware | `legacy_v02.legacy_q_to_current` |
| Legacy thumb q00/q01 | v0.2 q00 moves in-plane (= current CMC flexion), q01 out-of-plane (= current CMC abduction) | `legacy/README.md` |
| Constrained solver | APPROVED (M3a); SLSQP two-phase; heuristic kept as comparison baseline | `opposition.solve_pinch_constrained` |
| Thumb extension policy | control (none) · modest (MCP −10/−15°, IP −10/−20°) · stress (−30°) · beyond −30° not authorised | `tools/m3a_study.py` |
| Pinch types | all three in scope: pulp (first), tip (second), lateral (third); per-type provisional thresholds | `spec/opposition.json` checks_by_pinch_type |
| Variant E promotion | NOT requested; criteria tracked in `docs/candidate-model-Ec.md` | — |
| Contact-location plausibility | APPROVED (M3b): local per-bone patches, permitted patch pairs per pinch type; wrist-relative position is a diagnostic only; contact always "inferred" | `spec/contact_surfaces.json`, `gesture_os/contact.py` |
| Evidence levels R0/R1/R2 | APPROVED (M3b) | `gesture_os/reference_schema.py` |
| α, β, γ, coupling | to be estimated from data; current values exploratory defaults. M3b finding: β/γ confounded from landmarks | `docs/reports/m3b-identifiability.md` |
| Angular placeholders pulp 30° / tip 45° / lateral 40° | APPROVED as research diagnostics only, each tied to one vector definition | `docs/opposition-spec.md` §8 |
| Opposition vs contact geometry | RESOLVED (M4, APPROVED): active pass/fail uses the unified capsule + patch geometry `contact-v1` (opposition revision 5); pad/tip spheres retained verbatim as legacy `sphere-v0` for historical reproduction only | `docs/opposition-spec.md` §9, `gesture_os/opposition_contact.py` |
| Legacy wrist deviation conversion | APPROVED (M3b): versioned, handedness-aware | `legacy_v02.WristConversion` |
| Patch-alignment placeholders under contact-v1 | SUPERSEDED (M5): revision-5 metric `contact-v1/patch-centre-offset@1` kept as a diagnostic and for historical reproduction | `spec/opposition.json` checks_contact_v1 |
| Contact-v1 angular compatibility | APPROVED (M5, owner definition): `contact-v1/normal-opposition@1` = acos(clamp(−n_thumb·n_target)) at the modelled contact points (exact capsule contact on both patches, else nearest allowed-patch points = potential compatibility); 30/45/40° provisional placeholders for this metric only; opposition revision 6 | `docs/opposition-spec.md` §10 |
| Sampled patch-to-patch distance | DIAGNOSTIC, labelled APPROXIMATE (unsigned upper bound); pass/fail uses exact capsule quantities only | `opposition_contact.py` |
| Thumb axis parameterisation for fitting | APPROVED (M4): effective observable hinge axes (`m4-effective-axis-v1`); α/β/γ/k kept as versioned legacy with an exact mapping; β−γ, α (without anchor) and the zero offsets are gauges; discrete sign gauges resolved by `canonical()` | `docs/effective-axis-spec.md` |
| First real reference dataset | RGB-HJK (CC BY 4.0, R1, MediaPipe estimates) integrated with adapter `rgbhjk-adapter@1` | `spec/datasets.json`, `docs/reports/m4-rgbhjk.md` |
| RGB-HJK interpretation I1 (Trial_ID = grasp block, Grasp_ID = repetition) | M5: CONFLICT_RESOLVED_BY_DATA — publication Table 5 says Trial_ID = trial index, Grasp_ID = grasp category; the recorded values show the opposite roles (16° vs 96°, position means equal within ~3°). Original IDs kept verbatim; author confirmation requested | `docs/reports/m5-rgbhjk-semantics.md` |
| RGB-HJK interpretation I2 (grasp names per block) | M5: UNRESOLVED — not assigned (signatures do not confirm the description order) | adapter v2 |
| RGB-HJK interpretation I3 (angle definition) | M5: CONFIRMED (publication §2.5: 3D included angle); originals kept verbatim as `included_angle_3d_deg`; comparison only in this measurement space | `gesture_os/datasets/rgbhjk.py` (adapter@2) |
| M4 RGB-HJK outputs | HISTORICAL, marked PRE_SEMANTIC_AUDIT (values unchanged; frozen adapter `rgbhjk_v1.py`, tool `import_rgbhjk_m4.py`) | `*_M4_PRE_SEMANTIC_AUDIT.*` |
| MCP reachability gap | M5 assessment: neutral-configuration / in-plane splay geometry + unobserved abduction (+ small estimator tail); not a bound or range effect. No geometry/ROM/bound change (per directive) | `docs/reports/m5-rgbhjk.md` §3 |
| Unobserved joints in real-data fits | M5: thumb CMC decomposition, MCP abduction and DIP are NOT inferred (null by default); an explicitly labelled conditional display (CMC 0/0, abduction 0) is optional in the Hand Lab | `datasets/rgbhjk.py`, `RealDataPanel.tsx` |
| BHaM | AUDITED (M4): CC BY 4.0, R1 (R2 candidate pending uncertainty); thumb-axis validation promising via marker clusters; small adapter only | `docs/bham-audit.md` |
| Dataset licensing policy | APPROVED (M4): prefer CC0/MIT/CC BY 4.0; non-commercial data isolated to academic research; registry of source, version, licence, lineage, dependent outputs; raw data never committed | `spec/datasets.json` |
| Self-recorded camera pilot | APPROVED (M4): existing smartphone (+ optional second camera); 1 participant for debugging, 3–5 volunteers only after ethics/privacy review; R1 | `docs/pilot-capture-instructions.md` |
| BHaM thumb-axis study | M5: participant B002 (left hand, explicitly reflected); functional axes/centres from marker clusters; models compared in rotation space (C / Beff / Eeff; CMC K0/K/Free/FreeK); R1, one participant; further participants blocked by credential path | `docs/reports/m5-bham-thumb.md` |
| Phase-A self-capture | M5: tooling ready and tested (synthetic + runtime smoke test); recording NOT made (no camera in the cloud environment) — needs the developer | `docs/reports/m5-phase-a.md` |
| RGB-HJK ID mapping | M6 owner decision: data-driven mapping = PROVISIONAL INTERNAL MAPPING (`observed_block_id`, `observed_repetition_id`); paper-literal alternative kept per frame; raw IDs verbatim; author clarification requested; block-level results only with the mapping caveat; no categorical grasp comparison | adapter@3, `spec/datasets.json` |
| RGB-HJK handedness | 10 right-handed participants (publication): no independent left-hand validation | `spec/datasets.json` |
| Neutral splay | M6: calibration STUDY only (S0–S3). S0 legacy remains canonical fallback; S1/S2 are fitted to the saturated upper tail and are indistinguishable from constant unobserved MCP abduction; S3 not identifiable; no geometry/ROM change | `docs/reports/m6-splay-calibration.md` |
| Contact-v1 pass/fail | M6 owner decision: revision 7 — pass/fail purely geometric; normal compatibility = applicability-flagged diagnostic, never independent proof of contact; 30/45/40° versioned placeholders for applicable (near-contact) cases | `docs/opposition-spec.md` §11 |
| New experimental thumb variants | M6 owner decision: effective-axis representation preferred (inclined, non-parallel, parent-local axes; participant calibration; CMC coupling). Canonical and historical Bc/Ec unchanged; B002 values are participant-specific, never a global default | `docs/effective-axis-spec.md` §7 |
| BHaM multi-participant | M6: DONE, 28 usable participants (token stored as an environment secret). Effective axes beat the legacy hinge structure 27/28; CMC coupling helps 25/28; signed k OPEN (chirality confounded with detected side), \|k\| reported | `docs/reports/m6-bham-multi.md` |
| BHaM recorded side | Varies by participant; decided by the stronger of two motion cues; left hands explicitly reflected; disagreements flagged | `web/samples/m6_bham_handside.json` |
| Credentials | Never accepted through chat (text or images); only environment secrets / secure credential form | M6 directive §3 |
| Sensing architecture (M8) | PROPOSED research shortlist, NOT a selection: (1) dry multichannel sEMG band + IMU for the V1 controller (first test E1), (2) active acoustic band as the alternative; Full path: sEMG + EM ring after E1. No parts selected or purchased | `docs/reports/m8-sensing-feasibility.md` |
| V1 vs Full | M8: assessed separately; V1 gestures should rely on observable dynamics (static holds are weak for sEMG) | report §2, §6 |
| Training data licences (M8) | Product work only on commercially usable data (GRABMyo, Hyser, own recordings); emg2pose / Kaifosh release / putEMG are non-commercial; Ninapro licence not stated | `spec/datasets.json` |
| E1 experimental architecture (M9) | APPROVED by M9 directive: wrist sEMG + IMU primary; active acoustic fallback; ring conditional on demonstrated incremental benefit. sEMG NOT declared the 20-DOF winner | `docs/m9/README.md` |
| E1 acquisition principle | PROPOSED (M9): record 16 MONOPOLAR channels in two rings (20 mm) + REF + BIAS; derive bipolar/CAR in software (audit: bipolar fragile across days) | `docs/m9/hardware-requirements.md`, `docs/reports/m9-grabmyo-audit.md` |
| Research rig | PROPOSED (M9): Design B (open ADS1299, battery-only) for E1a/E1b conditional on a >= 1 kHz 16-ch link; A borrowed for calibration; C design-only after E1a. NOTHING PURCHASED | `docs/m9/rig-designs.md`, `docs/m9/bom.md` |
| E1 gates | APPROVED A1-A6 (directive) + PROVISIONAL P1-P3/W1; interval-based "demonstrated"; A5 p95 and A2 evidence rule pending confirmation | `research/m9/acceptance_gates.json` |
| Data manifests | APPROVED principle (M9): product = GRABMyo, Hyser, own recordings; non-commercial sets only in a separate permitted research environment; checkpoint provenance enforced | `spec/data_manifests/`, `gesture_os/data_provenance.py` |
| External actions in software | M9: dispatcher disabled by default; only allow-listed non-destructive commands; no built-in OS input injection | `gesture_os/rt/actions.py` |
| Acquisition link evidence (M10) | APPROVED rule (directive): an ADC's maximum rate is never path evidence; CANDIDATE = vendor documents the complete path; VERIFIED = our bench measurement. Required rate never reduced | `research/m10/transport_options.json` |
| Design B revision (M10) | PROPOSED: Cyton + Daisy NO-GO (125 Hz); B1 = PiEEG-16 + Raspberry Pi, battery-only, native 2 kHz capture (CANDIDATE); B2 = 2 x HackEEG (fallback, firmware needed); A = borrowed research-grade reference. NOTHING PURCHASED | `docs/m10/go-no-go.md` |
| Purchase (M10) | RECOMMENDED, NOT AUTHORIZED: B1-min bench kit (USD 695–1,195 excl. shipping/taxes) for bench/phantom verification only, plus lab access/loan | `docs/m10/go-no-go.md` |
| Primary montage (M10) | PER DIRECTIVE: 12 monopolar channels, 2 rings x 6, ~20 mm, GRABMyo-comparable; 16-electrode layout experimental; reference site UNDECIDED (GRABMyo does not state it) | `spec/emg_layouts/`, `docs/m10/electrode-layout-spec.md` |
| Body-contact gate (M10) | Software wear gate: human-signed independent reviewer sign-off (all 22 items, exact device config, unexpired) + separate owner authorization; it certifies nothing | `gesture_os/sensing/safety_gate.py` |
| Bench gates (M10) | PROPOSED thresholds BG1a–BG12 | `research/m10/bench_gates.json` |
| E1 statistics (M10) | PROPOSED procedure (two-sided 95 %, A1 strata consistency rule, registered plans, conservative event counting); targets unchanged from M9 | `research/m10/e1_statistical_plan.json` |
| External actions (M10) | `enabled` dispatcher requires a reviewed E1b gate record; none exists; shadow mode only | `gesture_os/rt/safeguards.py` |
| Calibration (M10) | Offline evidence: stale models unacceptable after re-donning; k = 1 example/gesture ~91 % (point estimate); previous-session data must be down-weighted (negative transfer with derived bipolar) | `docs/m10/calibration-experiments.md` |
| B1 status (M11) | PER DIRECTIVE: CANDIDATE until the exact purchased or loaned configuration passes the physical bench; no hardware result exists | `docs/m11/go-no-go.md` |
| Purchase (M11) | REQUESTED, NOT AUTHORIZED: B1-bench only (USD 700–1,205 itemized, excl. shipping/taxes); pay only after written quote, confirmed revision and a borrowing answer; prefer a loan if offered. B1-wear items not requested | `docs/m11/b1-min-purchase-request.md` |
| Body contact (M11) | NO-GO: needs bench pass, V0–V9, independent human-signed review (incl. S11.1–S11.6) and separate owner authorization; no reviewer identified | `docs/m11/safety-review-pathway.md` |
| REF/BIAS placement (M11) | UNDECIDED: olecranon / ulnar styloid etc. are candidates only; decided by the reviewer (S11.4) | `spec/emg_layouts/*.json` |
| Activation strategies (M11) | Replay comparison only (not E1 evidence); A (sustained confirmation + release) leading candidate for E1b shadow testing; thresholds only from E1b continuous recordings; selected configuration NOT interaction-safe | `docs/reports/m11-activation-study.md` |
| Rejection (M11) | Out-of-fold calibration to a nominal FRR replaces in-sample thresholds; unknown-gesture and held-out rest rejection NOT solved; thresholds per session | `docs/reports/m11-rejection-study.md` |
| Calibration (M11) | PER DIRECTIVE: k = 1 preferred experimental condition, not a pass; P2 NOT DEMONSTRATED; time includes prompts and processing (≤ 60 s quick, longer labelled extended) | `docs/reports/m11-calibration-feasibility.md` |
| E1 statistics (M11) | APPROVED two-sided 95 %; revision 2 procedures (A1 pre-registered consistency, A2 primary denominator + partial-exposure sensitivity, A4 not demonstrable in shadow, A5/A6 full distributions and failures); revision 1 kept | `docs/m11/e1-statistics-r2.md` |
| pieeg-core licence (M11) | AGPL-3.0-or-later (commercial licence offered): bench research use only; any distribution, network service or proprietary use needs legal review | `docs/m11/pieeg-license-audit.md` |
| BG7 inter-chip skew (M11) | OPEN for the architect: raw vs compensated for a constant, slip-free skew (BG7b + BG14) | `docs/m11/phantom-bench-protocol.md` |
| Inter-chip timing (M11b) | APPROVED principle (directive §1): two-level protocol, raw offset measured and reported; constant-skew correction only after independent calibration; corrected residual ≤ 50 µs PROVISIONAL; BG7 report-only, BG7b corrected residual, BG14a–f validity/stability/budget/ADC timing (other tolerances PROPOSED). Simultaneous sampling never inferred from read order. Resolves the M11 BG7 question | `docs/m11b/timing-spec.md` |
| Unknown gestures (M11b) | Replay finding: no method (A, background class B, open-set C, B + C, combined D1/D2) makes unknown movements safe; an explicit 'other' class is not a guarantee against novel movements; re-donning collapses all. External commands NO-GO | `docs/m11b/unknown-gestures.md` |
| Safe release (M11b) | A6 NOT DEMONSTRATED (receiver-confirmed stop unmeasurable in shadow mode). PROPOSED correction: STOP = classifier OR fast envelope detector (stop-only), continuous control only in sessions with a separable detector; premature-stop limit and a 1 → 3 target are open questions | `docs/m11b/release-latency.md` |
| Calibration (M11b) | PER DIRECTIVE: 65 s = EXTENDED_CALIBRATION for E1a and diagnostic E1b; ≤ 60 s proposed quick target; k = 1 preferred; ≥ 90 % only with lower bound ≥ 90 % (POINT_ESTIMATE_ONLY is not a pass); default-deny shadow mode after calibration. P2 minimum 36 trials PROPOSED | `docs/m11b/calibration.md` |
| E1 statistics (M11b) | Revision 3: posture × strategy APPROVED as the primary A1 stratification (cell rule `each_cell` recommended, PROPOSED); secondary subgroup consistency without per-stratum sample sizes; A2 background categories pre-registered (rest, walking, typing, carrying objects, deliberate unrelated gestures, transitions); revisions 1–2 kept | `docs/m11b/e1-statistics-r3.md` |
| Purchase (M11b) | REQUESTED, NOT AUTHORIZED: B1-bench not-to-exceed 1,600 USD incl. shipping/taxes (required 710–1,250 from listings/estimates, incl. logic analyser for BG14f); loan first; pay only after written quote, confirmed revision and loan answer. Procurement readiness ≠ acquisition verification | `docs/m11b/b1-min-purchase-request-final.md` |
| Procurement (M12) | B1-min preferred candidate, subject to owner approval; NTE 1,600 USD incl. shipping/taxes; NOT AUTHORIZED. Before payment: written itemized quotes, exact revision, native limits, loan answer, substitution check, reviewer pathway, analyser resolvability. All requests DRAFT (owner sends) | `docs/m12/procurement-status.md` |
| Logic analyser (M12) | APPROVED for the bench plan; no item selected or authorized. Requirements: timing ≥ 1 MS/s, SPI decode ≥ 16 MS/s at 4 MHz; LA0 acceptance before use | `docs/reports/m12-logic-analyser-requirements.md` |
| Hardware gates (M12) | APPROVED sequence H0 → H1 (separate acquisition authorization) → H2 (independent safety incl. S12.1) → H3 E1a (commands disabled) → H4 E1b shadow (registered, default-deny); external actions need a further reviewed gate. A bench pass never opens H2 | `research/m12/hardware_gates.json`, `gesture_os/sensing/hgates.py` |
| Inter-chip sync (M12) | APPROVED 8-step sequence; correction only when the sync verdict is SYNCHRONIZED and LA0 passed; raw timing always kept; sequential SPI readout never implies sequential acquisition. PiEEG-16 source: CLK_EN = 0 both chips, separate START opcodes (clock sharing UNDOCUMENTED). Fallbacks F1 verify B1, F2 documented HW sync, F3 single chip ≤ 8 ch (REDUCED_SCOPE_8CH, never counts), F4 borrow (preferred if B1 fails), F5 HackEEG × 2 not approved without sync proof | `docs/m12/timing-sync.md` |
| PiEEG-16 patient isolation (M12) | Must be independently assessed (S12.1); passing data-acquisition tests is not human-use approval | `research/m12/safety_checklist_addendum.json` |
| E1 statistics (M12) | Revision 4: A1 primary = POOLED under pre-registered posture-balanced sampling (APPROVED), REVIEW < 99 %, SEVERE < 95 % (APPROVED), subgroups frozen; P2 90 % unchanged, claim type registered, 36 = minimum only; U1 ≤ 1 % per armed unknown episode, one-sided 95 % (screening only, APPROVED); A6 strict, p95 diagnostic; PS1 3 / 1 / 0.1 per engaged minute PROVISIONAL; revisions 1–3 kept | `docs/m12/e1-statistics-r4.md` |
| Session-separability gate (M12) | APPROVED: continuous control only with a separable stop-only release detector; the classifier path is never a substitute (`require_release_detector`) | `docs/m12/release-and-unknown.md` §1 |
| Clutch redesign (M12) | PROPOSED for the architect: C1 discrete bounded steps as the E1b default for continuous tasks; C0 only in separable sessions with E1a PS1 ≤ 3/min; C2 lease, C3 fast resume, C4 independent dead-man input need decisions | `docs/m12/release-and-unknown.md` §4 |
| Unknown gestures (M12) | NO-GO; stored replay: no system passes U1 and none reaches 95 % intended success; best confirmed ≈ 30× the governing 1 per 8 h; default-deny retained | `docs/reports/m12-stored-results-vs-r4.md` |
