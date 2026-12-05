# E1 statistics, revision 4 (M12)

**Status:** plan `research/m12/e1_statistical_plan.json` (revision 4), evaluator
`gesture_os/sensing/gates_v2.py` (`rev >= 4` branches), report schema `gesture-os/e1-gate-report@5`.

- Revision 3 (`research/m11b/e1_statistical_plan.json`) is unchanged. Reports evaluated against it are identical (tested).
- Approved items come from architect directive M12 §3–§6.
- Intervals stay two-sided 95 % Clopper-Pearson or Garwood, except U1. U1 is one-sided and labelled as such.
- No real participant data exists; all checks are on synthetic logs (R0).

## 1. A1 activation: pooled primary claim (§3)

**Primary claim (APPROVED).** Pooled E1 feasibility of the acceptance strategy under pre-registered posture-balanced
sampling. The observation plan field `a1_primary` must register all of:

| field | meaning |
|---|---|
| `claim` | `"pooled"` |
| `acceptance_strategy` | strategy that carries the claim; other strategies are reported as comparisons only |
| `postures`, `posture_weights` | registered postures and sampling weights; the weights sum to 1 |
| `gestures` | vocabulary covered by the claim |
| `inclusion` | participants, sessions and block inclusion rule |
| `success_definition` | e.g. detection inside the registered window after the cue |
| `per_posture_claim` | optional; `true` adds a separate per-posture claim |

**Demonstrated only if all of these hold:**

- the pooled lower bound is ≥ 0.99 (368 zero-miss attempts);
- the planned posture mix equals the registered weights (tolerance 0.005);
- every registered block was completed;
- no block of the acceptance strategy is outside the registered postures or gestures.

**Scope of the claim.** The report field `supports` states that the result covers only the tested mixture:

- the registered postures and weights;
- the registered gestures;
- the participants who were tested.

It is never a claim for an untested posture or for a different mixture.

**Per-posture claim (optional).** A separate verdict. Each posture needs its own lower bound ≥ 0.99, i.e. 368 zero-miss
attempts per posture.

**Secondary consistency.** Strata are registered in `a1_secondary.strata`, chosen from:

- posture
- gesture
- participant
- session
- background
- movement

A stratum outside this list, or no registration at all, blocks the gate. Flags:

| flag | rule | effect |
|---|---|---|
| REVIEW | stratum point estimate < 0.99 | review required; not an automatic failure |
| SEVERE | stratum point estimate < 0.95 | severe engineering concern (`severe_engineering_concern`) |
| SYSTEMATIC | ≥ 3 misses in a level with a one-sided binomial excess over the pooled miss rate (p < 0.05), or ≥ 3 consecutive misses in a block (`outcomes`) | investigate before any further claim |

- Flags never change `demonstrated`.
- Heterogeneity tests (chi-square) are reported per stratum.

**Frozen subgroups.** Subgroup definitions sit inside the registered observation plan, and its SHA256 is in the results.
Changing a stratum after the fact is a different plan, so every gate fails on integrity (tested). "Do not revise subgroup
definitions after viewing the held-out results."

## 2. P2 recognition after re-donning (§4)

- **Target:** 90 %, unchanged.
- **Claim type:** registered in `p2_primary.claim`.
  - `participant_specific`: Clopper-Pearson per participant. Each participant needs a lower bound ≥ 0.90; otherwise that
    participant stays in shadow mode (`recognition_status`).
  - `population_pooled`: Clopper-Pearson on the effective sample n / DEFF.
    - DEFF = 1 + (m − 1)·ICC: Kish design effect with the one-way ANOVA ICC.
    - Clusters: participant, or participant × session (`cluster`), which also covers within-session dependence.
    - Needs ≥ 5 clusters.
- **Calibration selection:** every participant's `after_recalibration` record must state
  `calibration_trials_disjoint: true`. Otherwise the gate is not demonstrated.
- **Diagnostic budget:** `diagnostic_budget: true` gives `DIAGNOSTIC_ONLY`, never a demonstration.
- **Trial count:** participants below the registered trial count cannot demonstrate.

**Planning table** at a true accuracy of 95 %, independent trials assumed (`calibration.p2_planning_row`, reproduced in
every report):

| trials | max failures | P(demonstrate) |
|---:|---:|---:|
| 36 | 0 | 15.8 % |
| 231 | 14 | 81.6 % |
| 434 | 31 | 98.0 % |

36 is the mathematical zero-failure minimum, not a practical default. The template registers 231 trials per participant.

## 3. A6 safe stop (§6)

- **Strict census.** Every detected release (event 3, software_detection) must be followed by a receiver-confirmed stop (event 6) within
  100 ms. A missing confirmation is a failure.
- **p95 and the distribution are diagnostic only.** They are labelled in `distribution_label` and never rescue the census
  (tested).
- **Six events.** When `release_events` records the six events of `rt/release.py` (physical_release, first_indication,
  software_detection, release_decision, receiver_stop_command, receiver_confirmed_stop), each interval is reported
  separately, with missing counts per event. A6 = software_detection → receiver_confirmed_stop. Detector latency
  (physical_release → software_detection) is diagnostic.
- **Session-separability gate (APPROVED).** Releases count only from sessions that record `detector_separable: true` in
  `safe_stop`. A session without a separable stop-only detector runs without continuous control. The slower classifier path
  is never a substitute (runtime side: `InteractionConfig.require_release_detector`).

## 4. U1 unknown-episode screening (§5): screening only

- **Unit:** potential commands per armed unknown episode on the held-out categories registered in
  `unknown_screening.heldout_categories`.
- **Bound:** one-sided 95 % Clopper-Pearson upper bound, labelled separately from the two-sided framework. Zero events
  need ≥ 299 episodes.
- **Credited only if all of these hold:**
  - the upper bound is ≤ 1 %;
  - the registered episode count was reached;
  - the A1 pooled point estimate in the same plan is ≥ 95 %. This keeps the system from looking safe by never activating.
- **Excluded episodes:** episodes from unregistered categories are listed and excluded.
- **Hourly conversion.** With the registered `episodes_per_hour_assumed`, the report converts to potential commands per
  hour against the governing requirement (≤ 1 unintended action per 8 h = 0.125/h). At 100 episodes/h, even a passing
  screen with 0/300 is about 1/h, roughly 8× too high.
- **Not sufficient for external actions:** `sufficient_for_external_actions` is always false. Default-deny is retained.

## 5. PS1 premature stops (§6): PROVISIONAL

**Levels per engaged minute:**

| level | limit |
|---|---:|
| early diagnostic | 3 |
| E1b shadow readiness (gate target) | 1 |
| long term | 0.1 |

**Rules:**

- A level is met only through the upper bound of the Garwood interval.
- No level is credited while A6 has any deadline exceedance or missing confirmation. False stops are never reduced by
  delaying release.

**Reported with each result:**

- pooled and per participant × session rates;
- dispersion;
- intended-action completion (`hold_control.completed_actions / intended_actions`).

## 6. What revision 4 does not change

- A2–A5, P1 and P3 are as in revision 3.
- The dispatcher rule and integrity checks are unchanged.
- `external_actions_permitted` is false in every revision-4 report. External actions need a further reviewed gate
  (`safeguards.e1b_permitted`).
- Tests: `python/tests/test_m12_stats_r4.py` (14).
