# Engineering handoff — M11 B1 bench readiness, activation safety, calibrated rejection (2026-12-04)

Branch `m11-b1-bench-readiness` (base `m10-acquisition-verification`). **Nothing purchased, borrowed, quoted or worn. No
vendor, laboratory or reviewer contacted. No human testing. ActionDispatcher disabled.** Hand model unchanged.
Index: `docs/m11/README.md`. Recommendation: `docs/m11/go-no-go.md`.

**Implemented:**

1. **B1-min purchase request (§1)** — `docs/m11/b1-min-purchase-request.md`, `research/m11/b1min_package.json`.
   - B1-bench (requested): PiEEG-16 USD 450 (Elecrow listing, "In stock"), Raspberry Pi 4, SD card, cooling, two power banks,
     test-signal source, passive phantoms, leads. **USD 700–1,205 required**, excluding shipping and taxes.
   - B1-wear (not requested): safety review, electrodes, reviewer-approved leads, carrier, modifications. Bought only after
     bench pass + V0–V9 + signed review + owner authorization.
   - Pre-payment checklist: PP1 quote PARTIAL (listing only), PP2 board revision OPEN, PP3/PP4 compatibility DOCUMENTED,
     PP5 bench components DONE, PP6 borrowing OPEN, PP7 reviewer OPEN.
2. **Compatibility (§2)** — `docs/m11/compatibility.md`, `research/m11/pieeg_native_path.json`. Read from source
   (pieeg-core 0.5.1 @ 0ff3003, pieeg-server 0.52.1 @ b7db5e2, PiEEG-16 repo @ c4f0498). 20 caveats, each tied to a bench
   test. The most important:
   - C1/C2: the stock recorder drops sequence numbers and silently drops queued frames → our own capture tool is used;
   - C3: unknown rates silently fall back to 250 SPS → the tool allows only 1000/2000;
   - C4: no 12-channel mode → 12-ch rows record 16 and keep 6 per chip;
   - C5: chip 2 is started and read after chip 1 → BG7 question below;
   - C9: real-time priority failure is only a warning → the tool refuses non-RT reads;
   - C12/C13: decode scale (0.268 vs 0.536 µV/count) and negative offset questionable → T14 decides;
   - C20: no patient isolation; not a medical device.
3. **Phantom-bench readiness (§2)** — `docs/m11/phantom-bench-protocol.md`, `research/m11/bench_matrix.json`.
   - Four configurations (12/16 ch × 1/2 kHz), T1–T14, gates BG1a–BG18, stop rule.
   - Capture tool `bench/pieeg_capture/pieeg_capture.py` (refuses `contact=body`); importer `gesture_os/rt/pieeg_import.py`;
     runner `tools/m11_bench_run.py`.
   - Simulated self-test (R0, `docs/reports/m11-bench-selftest.md`): every injected impairment is caught (visible and
     silent loss, duplicates, chip slips, bad frames, non-RT, wrong scale, stock-CSV queue drops).
   - **No hardware result exists. B1 stays CANDIDATE.**
4. **Safety (§3)** — `docs/m11/safety-review-pathway.md`, `research/m11/safety_checklist_addendum.json` (S11.1–S11.6).
   - Reviewer requirements and candidate categories; **no reviewer identified, no identity invented**.
   - Manufacturer statements quoted as vendor conditions, not safety evidence.
   - REF/BIAS placement UNDECIDED: `placement_status` in both wear layouts (candidates only; reviewer decides, S11.4);
     guarded by `test_m11_safety_status.py`.
5. **Activation strategies (§4)** — `gesture_os/rt/activation.py`, `InteractionManager(activation=...)`,
   `tools/m11_activation_study.py`, `docs/reports/m11-activation-study.md`.
   - A: sustained confirmation + release; B: two-stage (B-double, B-close); C: gesture + IMU; D: current hold (control).
   - Selection frozen on development participants 1–10 (2026-12-04T20:05:10Z) before held-out 11–20. The selection rule was
     revised once on development data only (transition tolerance, documented in the tool).
   - Held-out, same-day (spliced replay; rates are per replayed hour, **not A2 estimates**):

     | strategy | episode success (worst participant) | unintended activations / h | unintended commands / h | aborted 0.6 s openings that armed |
     |---|---|---:|---:|---|
     | D (control) | 84 % (62 %) | 114.0 | 74.0 | 33/35 |
     | A | 85 % (75 %) | 8.1 | 5.9 | 0/39 |
     | B-double | 80 % (62 %) | 9.6 | 11.1 | 0/39 |
     | B-close | 65 % (21 %) | 0.0 | 0.0 | 0/40 |
     | C (oracle IMU) | 85 % (67 %) | 115.5 EMG candidates; 0.7–30 with ASSUMED IMU false-event rates | – | needs IMU |

   - After re-donning, every strategy collapses: 22–38 % success (stale model), 35–66 % (k = 1).
   - Latency onset → command, median: D 2.12 s, A 3.33 s, B 3.5 s (these include a fixed 2.0 s replayed hold).
   - Clutch release: median 0.08–0.18 s, max 0.24 s, 0 missing (decision side).
   - E1b continuous shadow protocol for real thresholds: `docs/m11/e1b-activation-protocol.md` (BLOCKED on body contact).
6. **Calibrated rejection (§4)** — `gesture_os/sensing/rejection.py`, `RestEnergyGate`, `tools/m11_rejection_study.py`,
   `docs/reports/m11-rejection-study.md`.
   - Out-of-fold thresholds realize roughly the nominal FRR (nominal 5 %: 5.8 % dev / 8.9 % held-out) where the M10
     in-sample threshold gave 21.6 % / 42.5 %.
   - **Unknown gestures not solved:** held-out, 71 % of non-vocabulary windows accepted; 90 % of non-vocabulary trials could
     issue a command.
   - **Rest not solved on held-out:** the rest gate helped development participants (3.19 % → 0.03 % rest → gesture) but not
     held-out ones (1.38 % → 1.35 %); after re-donning with k = 1, 11.7 % of held-out rest windows were labelled a gesture.
   - Stale thresholds after re-donning reject 53 % of known windows (held-out): thresholds are per session.
7. **Calibration feasibility (§5)** — `calibration_time_s`, `label_calibration`, `tools/m11_calibration_feasibility.py`,
   `docs/reports/m11-calibration-feasibility.md`.
   - Total time includes instruction, prompts, lead-in, rest and processing (overheads ASSUMED; processing measured on the
     container, not on a Pi). Quick (≤ 60 s central) only for k = 1 with 2–3 s holds (41 s, 49 s); k = 1 with 5 s holds is
     65 s (extended).
   - Accuracy after re-donning, k = 1, 3 s holds, weighted w = 0.5: 87.8 % (day-29 test), 90.0 % (held-out participants),
     worst participant 69–75 %. P2 **NOT DEMONSTRATED**; the 90 % criterion is not relaxed.
   - Negative transfer preserved and reported (cal-only vs weighted).
   - Quality cannot be estimated before interaction: estimator test AUC 0.39–0.73; an extra verification block AUC 0.51.
     Interaction must start in shadow mode after every donning.
8. **Statistics (§6)** — `docs/m11/e1-statistics-r2.md`, `research/m11/e1_statistical_plan.json` (revision 2),
   `gates_v2.py` (report `@3`). A1 pre-registered consistency strata; A2 primary denominator + partial-exposure sensitivity,
   all events counted, no independence/stationarity inferred, actual vs shadow separate; A4 NOT DEMONSTRABLE in shadow with
   separate components; A5/A6 full distributions, missing confirmations and deadline exceedances. Revision 1 unchanged.
9. **Licensing (§7)** — `docs/m11/pieeg-license-audit.md`, `research/m11/software_licenses.json`. pieeg-core
   AGPL-3.0-or-later (commercial licence offered); pieeg-server MIT; PiEEG-16 repo has no licence (removed 2026-06-27).
   Engineering audit, not legal advice.
10. **Go/no-go (§8.12)** — E1a: GO on readiness, BLOCKED on procurement. Body contact: NO-GO. External commands: NO-GO.

**Verified:**
Run locally on the final branch state (cloud container, 2026-12-04):

| check | command | result |
|---|---|---|
| Python suite | `cd python && python -m pytest -q` | **519 passed** (M11 files: 43 tests in 7 files) |
| fixtures fresh | `python tools/gen_fixtures.py --check` | pass (exit 0) |
| typecheck | `cd web && npm run typecheck` | pass (exit 0) |
| browser tests | `npm test` | **276 passed** (7 files) |
| build | `npm run build` | pass |
| CI (GitHub Actions) | `.github/workflows/ci.yml` on commit 7c50c36 | **success**: push run 47418026194 and pull-request run 47418072556 (python + web jobs) |

The study numbers above come from the tools' own runs on GRABMyo v1.1.0 (raw data not in the repository).

**Demonstration:**
- `cd python && python tools/m11_bench_run.py selftest` (simulated captures through the real capture tool).
- `python tools/m11_activation_study.py --report-only` regenerates the activation report from the stored JSON.
- Reports: `docs/reports/m11-*.md`. Data: `web/samples/m11_*.json`. No browser UI change.

**Limitations:**
- No hardware, no quote, no loan, no reviewer: criteria 1, 2, 4 partial; 6 blocked.
- All interaction, rejection and calibration numbers are GRABMyo replay (wet electrodes, seated static holds, spliced).
  They rank logic; they are not E1 evidence and set no thresholds.
- C uses ASSUMED IMU behaviour; calibration prompt overheads ASSUMED; Pi processing time unmeasured.
- Short holds are a truncated-hold proxy.

**Architecture decisions:**
- Activation strategies plug into `InteractionManager` without changing post-arming behaviour (same safeguards, one-shot,
  clutch, safe stop for all), so E1b compares activation only.
- Rejection thresholds are calibrated out-of-fold to a nominal FRR, per session.
- Statistical plan revisions are new files; earlier plans are never edited.
- The capture tool, not the stock recorder, is the bench data path (keeps per-sample sequence numbers).

**Questions for ChatGPT:**
1. BG7: apply the 50 µs inter-chip skew gate to raw data or to data compensated for a constant, slip-free skew (BG7b + BG14)?
2. E1b A1 strata to pre-register: posture × strategy, plus activity category for A2 — confirm?
3. Unknown gestures: thresholds do not solve them. Should M12 software work target a dedicated "other" class trained on
   non-vocabulary movements (needs suitable data), or rely on activation strategy A + shadow mode only?
4. Is the extended k = 1 / 5 s-hold calibration (65 s) acceptable as the labelled E1a/E1b setup?

**Next milestone:** owner decisions (purchase in principle or loan; quote; laboratory request; reviewer contact), then E1a
bench T1–T14 on the exact configuration. Body contact and E1b only after the signed review and owner authorization.
