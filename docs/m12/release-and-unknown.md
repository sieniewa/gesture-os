# M12 release latency, premature stops and unknown gestures (directive §5, §6)

**Status:**

- Analysis of stored M11b replay outputs only (GRABMyo spliced replay; R1 at best; not E1 evidence). No new study was run.
- New in M12:
  - the session-separability gate in the runtime;
  - revision-4 gates A6 / PS1 / U1 in the evaluator (`e1-statistics-r4.md`).
- The clutch redesign in §4 is **PROPOSED** for the architect's decision. Nothing in it is implemented as a default.
- Numbers come from `docs/reports/m12-stored-results-vs-r4.md` (`python/tools/m12_stored_evaluation.py`).

## 1. Session-separability gate (APPROVED) in the runtime

`InteractionConfig.require_release_detector = True` (default False reproduces M11b):

- The clutch engages only while a **separable** stop-only release detector is installed for the session
  (`InteractionManager.set_release_detector(calibration)` with the calibration from `EnvelopeReleaseDetector.calibrate`).
- Without one, the clutch is refused (event `clutch_refused:no separable release detector`). The session runs with discrete
  gestures only. The slower classifier release path is never used as a substitute.
- If the detector is withdrawn or becomes non-separable while ENGAGED, control stops at once. Re-engaging needs a separable
  detector and a quiet window.
- Every stop path stays active: the classifier clutch miss, `external_release`, and timeouts.
- Tests: `python/tests/test_m12_release_gate.py`.

**Separability in the stored replay** (calibration margin ≤ 0 dB = not separable):

| group | same day | re-donned, stale | re-donned, recalibrated (k1) |
|---|---|---|---|
| development P1–10 | 1/10 | 1/10 | 3/10 |
| held-out P11–20 | 3/10 | 3/10 | 2/10 |

Under the gate, those sessions would have no continuous control.

## 2. Release latency and premature stops

**Release latency (strict 100 ms census).**

- The replay measures physical release → software detection (events 1 → 3).
- A6 runs from detection to the receiver-confirmed stop (3 → 6), which is not measurable in shadow mode.
- Even so, every replay arm has releases over 100 ms on 1 → 3 alone:
  - frozen detector, held-out same day: 19 of 77;
  - classifier only: 61 of 77.
- The p95 is diagnostic and does not change this.

**Premature stops per engaged minute** against the PROVISIONAL levels:

| level | limit | stored replay (point, every arm) | met by any arm |
|---|---:|---|---|
| early diagnostic | 3 | 7.8–46.9 | no (lowest upper bound 13.0) |
| E1b shadow readiness | 1 | – | no |
| long term | 0.1 | – | no |

- The only arms with fewer false stops are the post-hoc longer classifier release windows (rw2/rw3: 7.8–14.4/min on
  development, same day). They release later (p95 0.25–0.33 s). The directive forbids reducing false stops by delaying release, so
  they are not candidates.
- Intended-action completion during holds was not recorded in M11b. E1 records it (`hold_control`).

**Why.** In the replay, a clutch hold is a wet-electrode static contraction spliced next to rest. The envelope fluctuates
within holds, so a detector fast enough for the release deadline also fires inside holds. Premature stops are fail-safe in
direction (the system stops) but break intended actions. At 20/min, continuous control is unusable.

## 3. Unknown gestures: open-set rejection vs intended success

Held-out participants, same day:

| system | intended episode success | background potential actions / h | accidental commands per armed unseen episode |
|---|---:|---:|---:|
| A + post0.9 (M11 leading) | 0.80 | 12.0 | 1.07 |
| D1: A + BC:knn + release confirmation | 0.66 | 5.1 | 0.67 |
| D2: A + BC:knn + confirmation gesture | 0.50 | 3.8 | 0.27 |

- **Each confirmation step lowers false commands and costs intended success.**
- **No system passes U1** (one-sided upper bound ≤ 1 % per armed episode). The lowest bound anywhere is 0.27, from a system
  whose intended success is 0.03. That is exactly the collapse the directive forbids optimizing towards.
- **No system reaches 95 % intended success**, so U1 cannot be credited for any of them.
- **Against the governing requirement** (≤ 1 unintended action per 8 h = 0.125/h), the best confirmed system is still about
  30× over (3.8/h).
- M11b did not store the background exposure, so the zero point estimates seen in the development group carry no bound.

**Decision basis for E1.**

- Unknown-gesture handling stays **NO-GO** and default-deny is retained.
- E1b registers U1 on held-out categories (299 armed episodes for a zero-event pass) next to A1. The U1 result only counts
  if the A1 pooled point estimate is ≥ 95 %.
- The selection rule must not trade A1 for U1. Any rejection threshold is frozen on development data, and both are reported
  together.

## 4. Clutch redesign (PROPOSED: architect decision)

The stored results show that hold-to-move continuous control with an EMG release cannot meet both the strict deadline and
even the early diagnostic premature-stop level, at least on this replay. Real hardware may behave differently, and E1a
should measure this before anything is abandoned. Options, none implemented as a default:

| option | idea | release deadline | premature stops | intended success / usability | requirements touched |
|---|---|---|---|---|---|
| C0 (current) | hold-to-move clutch, stop-only envelope detector, separability gate | detector must hit ≤ 100 ms | replay 8–47/min | fluid, if stable | A6, PS1 |
| **C1 discrete bounded steps** | no continuous hold: each confirmed command moves a bounded step (e.g. N lines / px); repeated steps by repeated gestures | no continuous action to stop (each step ends by itself; step duration ≤ the A6 deadline) | none by construction | less fluid; more gestures | A6 becomes trivially satisfied per step; A1/A2 per step command |
| C2 short lease | continuous action runs only under a lease ≤ (100 ms − processing − transport) renewed by positive clutch evidence; no renewal = stop | met by construction if the lease is short enough | same evidence problem: a missed renewal is a premature stop | as C0 | needs measured processing + transport (events 4 → 6) |
| C3 premature stop → fast resume | a premature stop is a real STOP; resume without a new activation only if clutch evidence returns within a short grace window AND the detector agrees | unchanged (the stop is immediate) | stop count unchanged, intended-action completion improves | better completion | reintroduces restart-on-misread risk, which the M11b quiet-window rule prevents: needs A2/PS1 analysis and explicit approval |
| C4 independent dead-man input | release signalled by a non-EMG contact (e.g. a touch or pressure contact on the band or ring) | depends on that input | depends on that input | likely best | **sensing/hardware architecture decision**; not a component selection by engineering |

**Recommendation for the architect.** Treat these as hypotheses for E1a, not conclusions.

- **E1a:**
  - measure C0 on real hardware: PS1 per engaged minute, intended-action completion, the six release events;
  - run C1 alongside as the fallback interaction for continuous tasks.
- **E1b shadow:** register C1 as the default for continuous tasks. Allow C0 only in sessions that pass the separability gate
  and only if E1a shows PS1 ≤ 3/min by the upper bound.
- **C3 and C4** need explicit approval before any implementation.
