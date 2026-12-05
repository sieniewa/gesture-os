# M11b go/no-go: updated E1a and E1b gates

**Status: recommendation to the project owner and the architect.** Nothing has been purchased, borrowed, quoted or worn. No
supplier, laboratory or reviewer has been contacted, and no person was tested. A "GO" is a request for an owner decision,
not an authorization. Stop condition (directive M11b): offline GRABMyo results do not enable external actions or human-wear
testing.

## Summary

| decision | verdict | what blocks it now | who unblocks it |
|---|---|---|---|
| **E1a**: phantom bench of B1 (no person connected) | **GO on readiness; BLOCKED on procurement** | owner approval of the not-to-exceed amount (1,600 USD) **or** a loan; before payment: written quote, confirmed revision, loan answer | owner |
| **E1b**: body-contact shadow recordings (dispatcher disabled / dry run) | **NO-GO** | E1a not run; no independent reviewer; pre-wear verification V0–V9 not done; REF/BIAS UNDECIDED; no owner body-contact authorization | reviewer, then owner |
| **External commands** (dispatcher `enabled`, E1b gate) | **NO-GO** | unknown movements still produce accidental commands; A6 not demonstrated; premature stops; post-re-donning recognition not demonstrated; no reviewed E1b gate record | not reachable in M11b |

`safety_gate.wear_permitted` = false; `safeguards.e1b_permitted` = false; the dispatcher stays `disabled`.

## 1. E1a gates (phantom bench; R2 bench evidence about the acquisition path only)

E1a passes for a configuration only if every mandatory gate passes on the exact device configuration (`device_config_id`).
A missing measurement is a failure ("not measured").

| group | gates | source | change in M11b |
|---|---|---|---|
| continuity, rates, channel order, noise, CMRR, load, latency, thermal, IMU sync | BG1a–BG6, BG8–BG13, BG15–BG18 | `research/m11/bench_matrix.json`, `docs/m11/phantom-bench-protocol.md` | unchanged |
| inter-chip raw offset | **BG7**: report only (median, p1/p99, span, whole and sub-sample parts) | `research/m11b/bench_timing_gates.json` | replaces "raw skew ≤ 50 µs" |
| corrected residual | **BG7b**: p99 ≤ 50 µs (PROVISIONAL) on independent evaluation and sustained runs | `docs/m11b/timing-spec.md` | new |
| raw offset determined, correction validity, stability, sustained, budget, ADC timing | **BG14a–f** | same | new; BG14f needs the logic analyser |
| calibration time | 65 s = EXTENDED_CALIBRATION allowed in E1a | `gesture_os.sensing.calibration` | new class |

Stop rule (unchanged): if B1 fails continuity (BG1a/BG1b) at 1 kHz with 12 channels, stop B1 and recommend a borrowed
research-grade system or B2. An unstable or excessive inter-chip delay (BG14c/d/e) is a bench failure. If timing fails, the
fallback is within-chip bipolar derivations only, which is an architect decision.

## 2. E1b gates: shadow recordings with body contact (all must hold, in order)

1. **E1a passed** at the configuration to be worn, including BG7b and BG14.
2. **Pre-wear verification V0–V9** on that exact device (`docs/m10/pre-wear-verification.md`).
3. **An independent, qualified reviewer signs** the M10 checklist plus the M11 addendum S11.1–S11.6 for that
   `device_config_id`. The reviewer decides REF/BIAS placement. AI documentation is not a safety assessment.
4. **The owner separately authorizes body contact** (`safety_gate.wear_permitted`).
5. **The observation plan is registered before data collection** under statistics revision 3
   (`research/m11b/e1_statistical_plan.json`):
   - A1 posture × strategy cells and rule;
   - A1 secondary strata;
   - A2 background categories (rest, walking, typing, carrying objects, deliberate unrelated gestures, transitions);
   - P2 ≥ 36 trials per participant;
   - P3 session types.
6. **Dispatcher `disabled` or `dry_run`**. Executed actions while not enabled are an integrity error.
7. **Calibration:** QUICK, or EXTENDED_CALIBRATION in diagnostic E1b only. After every donning the session starts in
   shadow mode (`interaction_mode_after_calibration`).
8. **Instrumentation:** the six release events, with an independent physical release reference (event 1) where the reviewer
   permits it.

## 3. External commands: conditions before reconsidering (none met)

| condition | M11b evidence | status |
|---|---|---|
| unknown movements do not cause accidental commands at an approved rate | best combined system D2: 26.7 (unseen) / 16.3 (seen) accidental commands per 100 armed unknown holds, at 50 % intended success (`unknown-gestures.md`) | **FAIL**; no target approved (question) |
| A1 activation and A2 accidental actions demonstrated on real background (rev 3) | no body recordings | not measured |
| A6 ≤ 100 ms, detected release → receiver-confirmed stop | event 6 not measurable in shadow mode; software 4 → 5 takes µs (`release-latency.md`) | **NOT DEMONSTRATED** |
| release path corrected | fast detector OR classifier: held-out separable sessions p95 86 ms (1 → 3); 3/10 sessions not separable | PROPOSED correction, unverified |
| premature stops during a hold acceptably rare | 20–47 per engaged minute on the classifier path | **FAIL**; no limit approved (question) |
| post-re-donning recognition ≥ 90 % with a sufficient lower bound | 0 participant-sessions demonstrate (32 trials cannot); best approved-time pooled ≈ 91 % with a lower bound of ≈ 87 % (`calibration.md`) | **NOT DEMONSTRATED** |
| reviewed E1b external-action gate record | none | missing |

## 4. Next, in order

1. **Owner:**
   - send the university loan request;
   - request written quotes with the supplier questions;
   - approve or decline the 1,600 USD not-to-exceed (`b1-min-purchase-request-final.md`);
   - approach candidate reviewers (`docs/m11/safety-review-pathway.md`).
2. **Architect:**
   - the A1 cell rule (each cell vs pooled);
   - the P2 minimum trials and the E1 trial budget;
   - targets for accidental commands per armed unknown item and for premature stops per engaged minute;
   - a target for physical release → detection (1 → 3);
   - the separability session gate for continuous control;
   - the cross-chip timing fallback.
3. **With hardware (E1a):**
   - T1–T14 at the four configurations;
   - the timing protocol: calibration, logic-analyser capture, evaluation, sustained run, loopback;
   - report every gate, including failures.
4. **After review and owner authorization only:** E1b shadow recordings with the registered plan.
