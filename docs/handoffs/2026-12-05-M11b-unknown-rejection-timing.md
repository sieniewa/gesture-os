# Engineering handoff — M11b: unknown-gesture rejection, safe release, timing verification, final procurement request (2026-12-05)

Branch `m11b-unknown-rejection`, stacked on `m11-b1-bench-readiness` (PR sieniewa/gesture-os#15). **Nothing purchased,
borrowed, quoted or worn. No supplier, laboratory or reviewer contacted. No human testing. Dispatcher disabled; executed
external actions = 0. Canonical GOS-Hand-1 unchanged.** Stop condition honoured: no external action or human-wear testing is
enabled on the basis of offline GRABMyo results. Index: `docs/m11b/README.md`.

**Implemented:**

1. **Inter-chip timing, two-level protocol (§1)**
   - Code: `gesture_os/rt/skew.py`.
     - Offsets come from a two-tone phase (7.3 Hz and 100 Hz) plus a within-chip control pair.
     - Correction is per rate, only after ≥ 3 independent calibration restarts, and is sequence-aware: whole samples, or whole
       samples plus a causal linear fraction. Gaps become NaN rows.
     - DRDY/CS logic-analyser analysis covers conversion offset, readout latency, overruns, missed and repeated reads.
     - Host-receive audit and timestamp-reconstruction check.
   - Gates:
     - BG7 raw offset: report only;
     - BG7b corrected residual p99 ≤ 50 µs: PROVISIONAL;
     - BG14a–f: raw offset determined, correction validity, stability across restarts and rates, sustained ≥ 1,800 s with a
       drift upper bound, timing budget, ADC conversion timing.
   - Gate data: `research/m11b/bench_timing_gates.json`. Runner: `m11_bench_run.py timing` and `timing-selftest`. Spec:
     `docs/m11b/timing-spec.md`.
   - Session analysis now treats BG7 as report-only and lists BG7b/BG14 as pending. The M11 self-test reproduces with
     `timing_rules="m11"`.
2. **Unknown gestures (§3, highest priority) and strategies on unseen categories (§4)**
   - Methods: background class and open-set scorers (`rejection.py`); command confirmation (release / gesture) in
     `InteractionManager`.
   - Study `tools/m11b_unknown_study.py`:
     - 9 GRABMyo non-vocabulary gestures in 3 folds; unseen categories never trained, calibrated or selected;
     - participant split P1–10 / P11–20; development selection frozen before held-out;
     - day-29 re-donning; continuous episodes; shadow actions;
     - accidental commands counted apart from wrong-label errors; latency and calibration effort reported.
   - Findings: `docs/m11b/unknown-gestures.md`.
3. **Safe release (§5)**
   - Code: `gesture_os/rt/release.py` (six events; causal envelope in offline and streaming forms with identical evaluation
     instants; stop-only `EnvelopeReleaseDetector`, disabled when not separable) and `InteractionManager.external_release`
     (immediate STOP; re-engaging needs a quiet window).
   - Study `tools/m11b_release_latency.py`: detector configuration frozen on development before held-out; post-hoc rows
     labelled. Findings: `docs/m11b/release-latency.md`.
4. **Calibration (§6)**
   - `calibration_class`: QUICK ≤ 60 s / EXTENDED_CALIBRATION ≤ 65 s / NOT_APPROVED.
   - `recognition_status`: DEMONSTRATED only via the two-sided 95 % lower bound; POINT_ESTIMATE_ONLY is not a pass.
   - `interaction_mode_after_calibration`: default-deny shadow mode.
   - `tools/m11b_redonning_calibration.py`: per-participant post-re-donning analysis and E1 trial planning. Findings:
     `docs/m11b/calibration.md`.
5. **E1 statistics revision 3 (§2)**
   - Plan `research/m11b/e1_statistical_plan.json`; `gates_v2` revision-3 procedures (report `@4`).
   - A1: primary posture × strategy claim (`each_cell` or pooled rule, pre-registered) vs secondary subgroup consistency
     (participant, gesture, session, background, movement; detection latency). No per-stratum sample size; flags set
     `review_required`.
   - A2: pre-registered background categories (rest, walking, typing, carrying objects, deliberate unrelated gestures,
     transitions), with per-category and participant × category exposure. Actual and shadow kept separate.
   - P2: status and a minimum trial count. P3: classes and session types.
   - Revisions 1–2 unchanged. Doc: `docs/m11b/e1-statistics-r3.md`.
6. **Procurement (§7)**
   - Listings re-checked 2026-12-05.
   - Final owner approval request: required 710–1,250 USD (now including a logic analyser for BG14f); **not-to-exceed
     1,600 USD** including shipping and taxes.
   - Sequence: loan first → written quotes → pay only if the quote is ≤ the NTE and PP1/PP2/PP6 are closed.
   - Files: `docs/m11b/b1-min-purchase-request-final.md`, `research/m11b/b1min_purchase_request_final.json`.
7. **Go/no-go (§8.8):** `docs/m11b/go-no-go.md`.

**Verified (commands actually run, 2026-12-05):**

- `cd python && python -m pytest -q` → **580 passed** (98 s)
- `python tools/gen_fixtures.py --check` → exit 0 (fresh)
- `cd web && npm run typecheck` → no errors; `npx vitest run` → 276 passed (7 files); `npm run build` → built (chunk-size
  warning only)
- New tests:
  - `test_m11b_timing.py` (20)
  - `test_m11b_unknown.py` (20)
  - `test_m11b_release.py` (8)
  - `test_m11b_stats_r3.py` (10)
  - `test_m11b_procurement.py` (3)
- Studies re-runnable from the GRABMyo files (scratch, never committed). Stored reports are reproduced byte-for-byte from
  the stored JSON by tests. The re-donning analysis reproduces all 28 M11 pooled counts.
- CI (GitHub Actions `CI`) for 57bf579: push run **success**, pull_request run **success** (PR sieniewa/gesture-os#16)

**Demonstration:**

- Reports: `docs/reports/m11b-unknown-study.md`, `m11b-release-latency.md`, `m11b-redonning-calibration.md`,
  `m11b-bench-timing-selftest.md`.
- Commands:
  - `python tools/m11_bench_run.py timing-selftest`
  - `python tools/m11b_redonning_calibration.py --report-only`
  - `python tools/m11b_release_latency.py --report-only`

**Key results (GRABMyo replay; not E1 evidence):**

- **Unknown gestures: not solved.**
  - Held-out, same day, window level: A accepts 69 % of unseen-category windows. B accepts 55 % unseen / 17 % seen, so it
    mainly rejects what it was trained on. C (k-NN) accepts 68 %; B + C 54 % / 25 %.
  - Best combined D2 (A + B + C + confirmation gesture): 26.7 (unseen) / 16.3 (seen) accidental commands per 100 armed
    unknown holds, at 50 % intended success (minimum participant 12 %) and ≈ 5 s onset → command. M11 leading: 106.6.
  - Re-donning collapses every method.
- **Release:**
  - The 240 ms max is window/hop: hop phase 0–50 ms + 1–4 extra windows. Compute is 0.11 ms per window; dispatch takes µs.
  - Classifier path, held-out: median 152 ms, 79 % > 100 ms.
  - Fast detector OR classifier: median 72 ms; separable sessions (7/10) p95 86 ms, max 138 ms.
  - Premature stops: 20–47 per engaged minute.
  - **A6 NOT DEMONSTRATED** (event 6 unmeasurable in shadow mode).
- **Calibration:**
  - 0 participant-sessions demonstrate ≥ 90 % (32 test trials cannot: 32/32 gives a lower bound of 89.1 %).
  - Primary k = 1 / 3 s: 19 POINT_ESTIMATE_ONLY, 21 BELOW_TARGET; all 40 in shadow mode.
  - 65 s case: pooled ≈ 91 %, lower bound ≈ 87 %.
  - E1 needs ≥ 36 trials per participant; at a true 95 % accuracy, 231 (one participant) or 434 (all 10) for 80 %
    probability.
- **Timing self-test (R0):** the shared clock passes (raw 1,000 / 500 µs, corrected p99 3 µs). Six impairment scenarios fail
  as expected.

**Limitations:**

- Everything here is software or replay.
  - The timing evaluator is validated only on simulated captures.
  - GRABMyo has no daily-activity background, no real releases (splices), no IMU (strategy C is ASSUMED), and wet
    electrodes with experimenter placement.
  - Release latencies are optimistic and false stops during real releases are untested.
- Calibration totals use ASSUMED prompt overheads and container processing (not a Pi).
- The split-half quality threshold was validated only for the primary configuration.
- Prices are listings and estimates. pieeg.com was unreachable from this environment; an unverified 390 USD search snippet
  was not used. No board revision is confirmed. Procurement readiness is not acquisition verification.

**Architecture decisions:**

- Timing correction is applied to the data, never only to the numbers. Pairing is decided by sequence numbers; per-rate
  constants are allowed; calibration and evaluation runs are disjoint by run ID and restart. A missing measurement fails
  ("not measured").
- The release detector may only STOP. A session without a separable calibration keeps the classifier path; continuous
  control in such sessions is proposed to be disallowed.
- Calibration decisions default to deny. Nothing in software enables external actions without a reviewed E1b gate record.
- Revision-3 statistics separate the primary claim from secondary consistency analysis. Secondary flags require review but do
  not change the verdict.

**Questions for ChatGPT:**

1. **A1 rule:** `each_cell` (368 zero-miss attempts per posture cell of the acceptance strategy) or the pooled alternative?
   Also approve the secondary flag level (default = target)?
2. **P2:** approve a minimum of 36 trials per participant, and set the E1 trial budget given the planning table (e.g. 231 for
   80 % per-participant probability at a true 95 %)?
3. **Unknown movements:** a target for accidental commands per armed unknown item (none approved; best replay 16–27 per 100)?
4. **Release:**
   - a premature-stop limit per engaged minute;
   - a target for physical release → software detection (1 → 3), proposed p95 ≤ 100 ms in separable sessions, measured in
     E1b with a physical reference;
   - approval of the separability session gate for continuous control.
5. **Timing fallback:** if BG7b/BG14 fail on the real board, accept within-chip bipolar derivations only, or require hardware
   synchronisation (or B2)?
6. **Logic analyser:** approve its inclusion in the bench request (needed for BG14f)?

**Next milestone:** M12 per `ROADMAP.md`.

1. Owner actions:
   - loan request;
   - written quotes;
   - decision on the 1,600 USD NTE;
   - candidate reviewers.
2. E1a bench: T1–T14 plus the timing protocol, at 12/16 ch × 1/2 kHz, every gate reported.
3. Review and owner authorization, then E1b shadow recordings under statistics revision 3.
4. Software meanwhile: reduce premature stops on the hold clutch.
