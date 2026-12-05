# M11b calibration update: EXTENDED_CALIBRATION, the lower-bound rule, post-re-donning analysis

Architect directive M11b §6. Code: `gesture_os/sensing/calibration.py`:

- `calibration_class`
- `recognition_status`
- `interaction_mode_after_calibration`

Study: `python tools/m11b_redonning_calibration.py` → `docs/reports/m11b-redonning-calibration.md`,
`web/samples/m11b_redonning_calibration.json`. It reuses the M11 evaluation unchanged and reproduces all 28 M11 pooled counts.
**Software research on GRABMyo, not E1 evidence. P2 remains NOT DEMONSTRATED.**

## Rules now in code

| rule | implementation |
|---|---|
| 65 s = EXTENDED_CALIBRATION, E1a and diagnostic E1b only; ≤ 60 s = proposed quick target | `calibration_class` gives QUICK, EXTENDED_CALIBRATION or NOT_APPROVED (compared in whole seconds, half up). Statistics revision 3 (P3) checks the session type |
| ≥ 90 % after re-donning needs a sufficient lower bound | `recognition_status` gives DEMONSTRATED only when the two-sided 95 % Clopper-Pearson lower bound is ≥ 0.90. A point estimate ≥ 0.90 alone is POINT_ESTIMATE_ONLY, which is not a pass |
| uncertain calibration quality → shadow mode | `interaction_mode_after_calibration` defaults to deny. The result is `shadow` unless recognition is DEMONSTRATED, the time is recorded and approved, and a quality check ran without a warning. Even `eligible_for_e1b_gate` enables nothing: the dispatcher still needs a reviewed E1b gate record |
| k = 1 short-hold preferred; k = 2/3 and longer holds as comparisons | k = 1 at 3 s holds stays the primary configuration (frozen in M11); the comparisons are in the study |

## Post-re-donning findings (GRABMyo; every session is a separate donning)

- **No participant-session demonstrates ≥ 90 % in any configuration.** With GRABMyo's 32 test trials per participant this is
  impossible even at 32/32 (lower bound 89.1 %).
- **Primary (k = 1, 3 s holds, about 49 s):**
  - 40 participant-sessions: 19 POINT_ESTIMATE_ONLY and 21 BELOW_TARGET;
  - 3 split-half quality warnings;
  - all 40 stay in shadow mode;
  - pooled 86–90 % per unit.
- **65 s EXTENDED_CALIBRATION case (k = 1, 5 s holds):** pooled 90.6–90.9 % with lower bounds of 86.9–87.2 %. Per unit, 6–8
  of 10 participants reach a point estimate ≥ 90 %. It is the best configuration within the approved time classes.
- **Longer calibrations:** only k = 3 with 5 s holds (about 185 s, NOT_APPROVED) puts every participant's point estimate at
  ≥ 90 % in some units: test A day 29 and held-out day 8.
- **Between-participant heterogeneity** is significant (p < 0.05) in several k = 1 units. A pooled figure would hide weak
  participants, so the target is applied per participant.

## What E1 needs

- At least 36 post-re-donning trials per participant just to make demonstration possible.
- At a true 95 % accuracy:
  - 231 trials per participant give one participant an 80 % chance of demonstrating;
  - 434 per participant give an 80 % chance that all 10 do.
- At 97 %: 100 and 180 trials.
- At 99 %: 54 and 85 trials.

The trial count is a planning decision for the architect. The P2 minimum of 36 in statistics revision 3 is PROPOSED.

## Caveats

- Truncated-hold proxy: short prompts are simulated as the first H seconds of 5 s holds (M11).
- The calibration totals are ASSUMED. Prompt overheads are central estimates and processing was measured on a container CPU,
  not a Pi.
- The split-half threshold was frozen for the primary configuration only. Other configurations are treated as "quality not
  assessed" and therefore stay in shadow mode.
