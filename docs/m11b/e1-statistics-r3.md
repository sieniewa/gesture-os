# E1 statistical plan revision 3 (M11b)

Plan: `research/m11b/e1_statistical_plan.json` (revision 3). Evaluator: `gesture_os.sensing.gates_v2.evaluate_v2`; a plan with
`revision` ≥ 3 selects these rules and produces report schema `gesture-os/e1-gate-report@4`. Revision 2
(`research/m11/e1_statistical_plan.json`) and revision 1 stay unchanged, so earlier reports reproduce. Tests:
`python/tests/test_m11b_stats_r3.py`.

**Approved by the architect (M11b §2, §6):**

- posture × strategy as the primary A1 stratification;
- secondary reporting by participant, gesture, session/donning, rest vs background, arm/wrist movement and detection latency;
- pre-registered A2 background categories;
- 65 s EXTENDED_CALIBRATION for E1a and diagnostic E1b;
- the lower-bound rule for post-re-donning recognition.

**PROPOSED here:**

- the A1 cell rule (`each_cell` recommended);
- the secondary flag level;
- the P2 minimum of 36 trials per participant.

Gate targets are unchanged.

## A1: primary claim vs secondary consistency

| | primary acceptance claim | secondary subgroup consistency |
|---|---|---|
| stratification | posture × strategy, registered in the observation plan as `a1_primary` (`acceptance_strategy`, `postures`, `strategies`, `rule`) | participant, gesture, session (donning), background (rest vs activity), movement (arm/wrist); detection latency distribution per strategy and per cell |
| rule | `each_cell`: every posture cell of the acceptance strategy reaches the target through its Clopper-Pearson lower bound (368 zero-miss attempts per cell). Alternative `pooled_with_cell_point_estimates`: the strategy's pooled lower bound reaches the target and every posture cell's point estimate ≥ `min_cell_point_estimate` | intervals and chi-square homogeneity per stratum; **no per-stratum sample size** |
| effect | decides `demonstrated` | a level below `a1_secondary.flag_point_estimate` (default: the target), or heterogeneity p < 0.05, sets `review_required`; never changes `demonstrated` on its own |
| other strategies | comparison strategies get the same per-cell table; they make no acceptance claim and never block | – |

The verdict is NOT DEMONSTRATED in any of these cases:

- the primary claim is not registered;
- the acceptance strategy is not among the registered strategies;
- a registered block is missing or incomplete;
- a block lies outside the registered posture × strategy cells.

Blocks register `posture`, `strategy`, `session`, `background` and `movement`. Results may add `detection_latency_s` per block.

## A2: pre-registered background categories

- The plan requires the categories **rest, walking, typing, carrying_objects, deliberate_unrelated_gestures, transitions**.
  The observation plan must list all of them in `a2_background_categories`.
- Every registered monitoring period carries one registered `category`.
- Every registered category has at least one registered period.
- The primary claim is unchanged: actual unintended executed actions, upper bound ≤ 0.125/h, valid complete pre-registered
  periods as the denominator, events counted everywhere.
- New reporting, kept separate for actual and shadow: per category and per participant × category, with complete, incomplete
  and excluded hours, planned hours and events outside completed exposure. Shadow rates stay labelled "engineering estimate,
  NOT A2".
- A category whose actual point estimate exceeds the target sets `review_required`. No per-category exposure is required.

## P2 and P3 (calibration, M11b §6)

**P2: per participant.** Status is DEMONSTRATED (lower bound ≥ 90 %), POINT_ESTIMATE_ONLY (not a pass) or BELOW_TARGET.
Participants below the registered minimum of 36 trials are listed as *insufficient trials by design*. Every participant who
has not demonstrated gets `mode_after_calibration = shadow`.

The 36-trial minimum is PROPOSED: 36 is the smallest count whose error-free result reaches a lower bound of 90 %. For
planning:

- at a true 95 % accuracy, 231 trials give one participant an 80 % chance of demonstrating;
- 434 per participant give an 80 % chance that all 10 do (`docs/reports/m11b-redonning-calibration.md`).

**P3: calibration-time classes.**

| class | duration | permitted for |
|---|---|---|
| QUICK | ≤ 60 s | all sessions; the only class that demonstrates P3 |
| EXTENDED_CALIBRATION | ≤ 65 s | E1a and E1b_diagnostic only (`recalibration.session_type`); always labelled; an extended session of another type is listed as outside its permitted sessions |
| NOT_APPROVED | > 65 s | none |

## Questions for the architect

1. A1 rule: approve `each_cell` (368 zero-miss attempts per posture cell of the acceptance strategy), or the pooled
   alternative?
2. Approve the secondary flag level (default = the target) and the P2 minimum of 36 trials per participant?
