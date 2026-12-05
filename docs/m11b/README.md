# M11b: unknown-gesture rejection, safe release, timing verification, final procurement preparation

Directive: "M11 Review and Next Engineering Directive". **Nothing purchased, borrowed, quoted or worn. No supplier,
laboratory or reviewer contacted. No human testing. External commands disabled. Canonical GOS-Hand-1 unchanged.**

- Recommendation: `go-no-go.md`.
- Handoff: `docs/handoffs/2026-12-05-M11b-unknown-rejection-timing.md`.
- Stop condition honoured: no external action or human-wear test is enabled on the basis of offline GRABMyo results.

## Deliverables (directive §8)

| # | deliverable | status | document | code / data |
|---|---|---|---|---|
| 1 | BG7b/BG14 timing spec + bench instrumentation | **READY.** Two-level protocol: raw offset reported; correction only after independent per-rate calibration; corrected residual ≤ 50 µs PROVISIONAL; stability across rates, restarts and ≥ 1,800 s runs; four timing layers kept separate. Simulated self-test (R0): 7 scenarios behave as expected. No hardware measured | `timing-spec.md` | `gesture_os/rt/skew.py`, `research/m11b/bench_timing_gates.json`, `tools/m11_bench_run.py timing / timing-selftest`, `docs/reports/m11b-bench-timing-selftest.md` |
| 2 | unknown-class and open-set results | **DONE in replay.** A, B (background class), C (open-set: pooled / class / k-NN), B + C; unseen categories never trained; frozen dev selection. **Not solved** | `unknown-gestures.md` | `gesture_os/sensing/rejection.py`, `tools/m11b_unknown_study.py`, `docs/reports/m11b-unknown-study.md` |
| 3 | activation strategies on held-out unknown categories | **DONE in replay** (A, B-double, B-close, C with ASSUMED IMU, D; with and without rejection; confirmation modes) | `unknown-gestures.md` §3 | same |
| 4 | release-latency decomposition + failure analysis | **DONE in replay.** The 240 ms max is explained by window/hop; fast release detector PROPOSED; **A6 NOT DEMONSTRATED** (event 6 unmeasurable in shadow mode); premature stops are the main blocker | `release-latency.md` | `gesture_os/rt/release.py`, `InteractionManager.external_release`, `tools/m11b_release_latency.py`, `docs/reports/m11b-release-latency.md` |
| 5 | post-re-donning calibration analysis | **DONE in replay.** Lower-bound rule and default-deny shadow mode in code; 0 participant-sessions demonstrate ≥ 90 % (32 trials cannot); E1 trial planning. **P2 NOT DEMONSTRATED** | `calibration.md` | `gesture_os/sensing/calibration.py`, `tools/m11b_redonning_calibration.py`, `docs/reports/m11b-redonning-calibration.md` |
| 6 | supplier quotations and loan options | **PARTIAL.** Public listings re-checked 2026-12-05 (PiEEG-16 450 USD, in stock; no revision shown). **No quotation**: requesting one is an owner action. Loan: request text ready (`docs/m11/borrowing-feasibility.md`), owner action | `b1-min-purchase-request-final.md` | `research/m11b/b1min_purchase_request_final.json` |
| 7 | phantom-bench purchase request with final costs | **READY for owner decision.** Required 710–1,250 USD from listings and estimates (incl. a logic analyser for BG14f); **not-to-exceed 1,600 USD** incl. shipping and taxes; loan first; pay only after quote, revision and loan answer | `b1-min-purchase-request-final.md` | same |
| 8 | updated E1a/E1b go/no-go gates | E1a **GO on readiness, BLOCKED on procurement**; E1b body contact **NO-GO**; external commands **NO-GO** | `go-no-go.md` | `research/m11b/e1_statistical_plan.json` |
| 9 | tests, reports, CI | see the handoff (results as run) | handoff | `python/tests/test_m11b_*.py` |

Also in M11b:

- E1 statistics revision 3: A1 primary posture × strategy vs secondary consistency; A2 pre-registered background
  categories; P2 lower-bound status; P3 calibration classes (`e1-statistics-r3.md`).
- EXTENDED_CALIBRATION (65 s) class for E1a and diagnostic E1b (`gesture_os.sensing.calibration.calibration_class`).
