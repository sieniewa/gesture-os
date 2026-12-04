# Engineering handoff — M10 acquisition verification, safety-review preparation, E1a readiness (2026-12-04)

Branch `m10-acquisition-verification` (base `m9-semg-rig-design`). **Nothing purchased, borrowed or worn. No vendor contacted.
No human testing. ActionDispatcher stays disabled.** Hand model unchanged. Index: `docs/m10/README.md`.

**Implemented:**

1. **Acquisition-link table** (`research/m10/transport_options.json`, `docs/m10/transport-capability.md`). 11 options, each with
   hardware revision, firmware/software version, channels, rate, link, evidence level, throughput, loss behaviour,
   timestamping and price/availability. The evidence rule is enforced in code: an ADC maximum rate is never path evidence.

   | option | status | reason |
   |---|---|---|
   | OpenBCI Cyton + Daisy (M9 design B as specified) | **NO-GO** | 16 ch at 125 Hz RF / 250 Hz SD (vendor docs) |
   | Cyton + Daisy WiFi shield | **NO-GO** | discontinued |
   | single HackEEG | **NO-GO** | 8 ch |
   | **PiEEG-16 + Raspberry Pi, native capture** | **CANDIDATE** | vendor software documents 16 ch × 2 kHz local capture with per-sample sequence numbers; not bench-measured |
   | HackEEG ×2 | UNVERIFIED | single chip-select firmware |
   | PiEEG live stream | UNVERIFIED | – |
   | Mentalab Explore Pro | UNVERIFIED | "up to 1 kHz Bluetooth"; RFQ |
   | OTB Muovi, OTB Sessantaquattro+, TMSi SAGA | UNVERIFIED | RFQ / loan |
   | BioSemi ActiveTwo | CANDIDATE | 2048 Hz; loan only (purchase ~EUR 18k) |

2. **Vendor specifications and quotations.**
   - Specs with source links and commit hashes are in the table.
   - RFQ texts (common 9 questions plus vendor-specific additions) and a university lab-access request are in
     `docs/m10/vendor-rfq.md`.
   - **No quotation has been requested**; this is an owner action.

3. **Cost comparison** (`docs/m10/cost-comparison.md`; specialist safety review, shipping and taxes excluded):

   | configuration | total known (USD) | note |
   |---|---|---|
   | B1 (PiEEG-16 + Pi, bench and wear stage) | 925–2,075 | – |
   | **B1-min (bench kit only)** | **695–1,195** | – |
   | B2 (HackEEG ×2) | 1,390–2,690 | + firmware work |
   | A-lab / A-rent | 35–140 | + quote |
   | BioSemi purchase | 18,935–21,740 | – |

   The ~USD 3,000 figure is treated as a planning target, not a ceiling.

4. **Safety-review package** (`docs/m10/safety-review-package.md`, `research/m10/safety_checklist.json`):
   - qualified-reviewer requirements, the 10 directive areas as 22 checklist items, and a sign-off template;
   - `safety_gate.wear_permitted` (software wear gate) blocks `contact="body"` recordings unless all of the following hold:
     a human-signed independent sign-off covers the exact device configuration, all items pass, it is unexpired, and the
     owner has separately authorised body contact.
   - It certifies nothing, and no sign-off exists.

5. **Pre-wear electrical verification plan** (`docs/m10/pre-wear-verification.md`):
   - stages V0–V9 with hold points H1–H5;
   - phantoms first; mains-powered instruments only with no person present; no charging while worn.

6. **Electrode layout** (`spec/emg_layouts/`, `docs/m10/electrode-layout-spec.md`, `gesture_os/rt/layout.py`):
   - primary GRABMyo-comparable layout: 12 monopolar channels, 2 rings × 6, 20 mm spacing; 16-electrode layout experimental;
   - bipolar and CAR derived in software; placement metadata validated.
   - The GRABMyo reference site is not stated in the publication: **UNDECIDED**.
   - Recorder `emg-session@2`:
     - raw int32 counts with scale, per-sample sequence numbers, host rx timestamps, `contact` field;
     - wear gate enforced; all validation before any write (partial-write bug fixed); `@1` still readable.

7. **E1a bench protocol** (`docs/m10/e1a-bench-protocol.md`; tests T1–T11; PROPOSED gates BG1a–BG12):
   - Analysis in `gesture_os/rt/bench.py`, including phase-continuity detection of **silent** drops that sequence counters
     cannot see (kernel DRDY queue overflow).
   - Synthetic self-test: all injected impairments are flagged (25 visible lost samples, 9 silent drops, 180 µs chip skew,
     8 µV noise, 20–90 ms transport delay); the clean session passes all gates.

8. **Calibration study** (GRABMyo v1.1.0, 12 wrist monopolar channels; `docs/m10/calibration-experiments.md`,
   `docs/reports/m10-calibration-study.md`):
   - Methods: fresh / stale / k = 1, 2, 3 / calibration-only / pooled / weighted / adaptation / session-independent init.
   - Selection on development data (participants 1–10, day 8) was frozen to JSON before testing. Test A = day 29; Test B =
     held-out participants 11–20 (downloaded for this purpose, SHA256-verified, never committed).
   - Results (participant-mean trial accuracy):

     | condition | accuracy |
     |---|---|
     | stale model | 67–79 % |
     | session-independent init without calibration | 52–63 % |
     | k = 1 (`weighted`, w = 0.5) | 90.9 % on each of the three test sets (95 % CI lower bounds 84.7–87.5 %); 7–8 of 10 participants ≥ 90 % |
     | k = 2–3 | 94–96 % |

   - k = 1 is 40 s of holds; k = 2–3 exceed the 60 s re-calibration target with 5 s holds.
   - **Negative transfer:** equal-weight pooling of old-session data hurt the derived 6-ch bipolar montage (−5.6 to −9.4 pp on
     development and Test A); down-weighting removed it; no harm with 12-ch monopolar.

9. **E1 evaluator v2** (`gesture_os/sensing/gates_v2.py`, `research/m10/e1_statistical_plan.json`,
   `docs/m10/e1-statistical-evaluation.md`):
   - explicit assumptions per gate;
   - A1 stratified (participant, gesture, condition, combinations) with a consistency rule;
   - results must reference a registered observation plan (SHA256); incomplete or unregistered blocks/periods → not
     demonstrated; their events still count;
   - actual vs shadow external actions reported separately;
   - integrity errors invalidate the file: executed actions while disabled, `enabled` without an E1b gate, or a plan/config
     mismatch;
   - sample size given failures (368 / 555 / 720 / 874 attempts for 0–3 misses);
   - A5 p95 with outliers listed; A6 receiver-side census, with missing stops counted as failures.

10. **Interaction safeguards** (`gesture_os/rt/safeguards.py`, `docs/m10/interaction-safeguards.md`):
    - Implemented: posterior/margin rejection; Mahalanobis open-set rejection calibrated on training windows; IMU motion-gate
      interface; reject = rest / clutch miss; quiet-before-activation; one-shot auto-disarm.
    - `ActionDispatcher("enabled")` raises `PermissionError` without a reviewed E1b gate record; shadow actions are counted.
    - Held-out replay (5 non-vocabulary movements included; 320 configurations; development-frozen selection):

      | configuration | unintended commands / replayed h | episode success | unintended activations / h |
      |---|---:|---:|---:|
      | naive (M9 interaction) | 644 | 86 % | 18.5 |
      | selected (posterior 0.9, 5 confirmations, one-shot) | 105 | 82 % | 37 |

11. **Go/no-go** (`docs/m10/go-no-go.md`): details under Architecture decisions.

12. Tests, docs, CI: 39 new M10 tests; DECISIONS, ROADMAP, CHANGELOG and CLAUDE.md updated; M9 docs point to `emg-session@2`;
    data/privacy prerequisites before E1c listed in `docs/m10/data-privacy-e1c.md`.

**Verified:**

| check | command | result |
|---|---|---|
| Python suite | `cd python && python -m pytest -q` | 474 passed (39 in `test_m10_*.py`) |
| fixtures | `python tools/gen_fixtures.py --check` | OK |
| typecheck | `cd web && npm run typecheck` | OK |
| browser tests | `npm test` | 276 passed |
| build | `npm run build` | OK |

- Calibration study and interaction replay were re-run from cached features with the frozen selections; the selection checks
  passed (`reselected: false`).
- Audit note: the first calibration run froze its selection, then stopped on a bookkeeping `KeyError` before writing any test
  result. The re-run reproduced the identical development summary.
- CI runs on the PR.

**Demonstration:**

- `docs/m10/README.md` indexes outputs 1–12.
- `python tools/m10_bench_analysis.py --synthetic` runs the bench self-test.
- Reports: `docs/reports/m10-calibration-study.md`, `m10-interaction-replay.md`, `m10-bench-synthetic.md`,
  `docs/m10/transport-capability.md`, `cost-comparison.md`.

**Limitations:**

- **No path is bench-verified.** "Verified" in the completion criterion is reached only at documentation level (CANDIDATE),
  because hardware purchase or loan is not authorised.
- No quotations requested; prices are listings, secondary sources or estimates.
- No safety review requested.
- Calibration and replay results are offline, wet-electrode, seated GRABMyo data (R1-signal): no dry-electrode inference, no
  daily background activity.
- Replay rates are per replayed hour of spliced data, not A2 estimates.
- Bench gates, the E1 statistical procedure and the safeguard thresholds are PROPOSED.
- The IMU motion gate is untested on real IMU data.

**Architecture decisions:**

- Path-evidence rule and status taxonomy (NO-GO / UNVERIFIED / CANDIDATE / VERIFIED).
- Design B revised: B1 = PiEEG-16 native capture (battery-only); B2 = HackEEG ×2 fallback; A = borrowed research-grade reference.
- Recorder `emg-session@2` with body-contact wear gate.
- E1 evaluator v2 with registered observation plans; E1b gate required before any external action.
- Selections in studies are frozen on development data before testing.
- Go/no-go recommendation:
  - **GO (requested decision):** buy the B1-min bench kit for phantom/bench verification only.
  - **GO in parallel:** university lab access or a loan for an A reference.
  - **NO-GO:** body contact until bench gates pass, V0–V9 is complete, the independent reviewer signs, and the owner authorises.
  - **NO-GO purchases:** Cyton + Daisy, single HackEEG, BioSemi purchase, and Mentalab until it confirms ≥ 1 kHz at 16 ch.
  - **Stop rule:** B1 fails continuity at 1 kHz × 12 ch → switch to A or B2.

**Questions for ChatGPT:**

1. Approve requesting the owner's authorization for the B1-min bench kit (USD 695–1,195 excl. shipping/taxes), bench/phantom only?
2. Confirm the PROPOSED statistics:
   - two-sided 95 %;
   - the A1 stratum consistency rule;
   - events in incomplete periods count but their hours do not;
   - A4 not demonstrable in shadow mode.
3. The GRABMyo reference/bias site is not published. Should E1 fix REF at the olecranon/ulnar styloid region (common practice)
   or keep it UNDECIDED until the reviewer weighs in?
4. Activation needs its own safeguard (unintended activations rose with one-shot). Should E1b compare a dedicated activation
   sequence (e.g. double gesture or gesture + IMU tap) against the hold?
5. Is k = 1 calibration (point estimate ~91 %, lower bound below 90 %) acceptable as the E1 re-calibration default, with
   k = 2 when time allows?

**Next milestone:** M11 (needs owner authorization):

- B1-min bench verification T1–T11 at 12 and 16 ch, 1 and 2 kHz;
- RFQs and lab access;
- independent pre-wear safety review of the bench-verified configuration;
- E1b in shadow mode with registered observation periods;
- activation-safeguard and open-set calibration experiments.
