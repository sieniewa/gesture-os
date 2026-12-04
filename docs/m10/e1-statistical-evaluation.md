# M10 E1 statistical acceptance evaluation (evaluator v2)

Plan: `research/m10/e1_statistical_plan.json` (PROPOSED procedure). Evaluator: `python/gesture_os/sensing/gates_v2.py`.
Tests: `python/tests/test_m10_gates_v2.py`. Gate **targets and statuses are unchanged** from `research/m9/acceptance_gates.json`
(A1–A6 APPROVED; P1–P3 PROVISIONAL). The M9 evaluator (`gates.py`, `e1-results@1`) is kept for the M9 replay.

## What a demonstration means

The directive's figures are reproduced exactly by the evaluator (`test_sample_size_rules`):

- **A1 ≥ 99 % activation:** 368 consecutive detected attempts with zero misses give a two-sided 95 % Clopper–Pearson lower
  bound of 99 %. This assumes independent, representative attempts.
- **A2 ≤ 1 unintended external action / 8 h:** about 29.5 event-free monitored hours give a two-sided 95 % Poisson upper
  bound of 0.125 /h. This assumes a stationary rate.

These are **conditional statistical demonstrations, not guarantees**. Every gate in the report carries its assumptions,
method and demonstration rule, and a point estimate never counts as a pass. Each observed failure or event raises the
requirement:

- `trials_needed_given_failures` gives the attempts needed for A1 given the observed misses (1 miss → 555, 2 → 720,
  3 → 874 at 99 %);
- `hours_needed_given_events` does the same for A2.

## Rules implemented (directive §6)

| directive requirement | implementation |
|---|---|
| participant-level and pooled results separately | every proportion/rate gate reports pooled and per participant (P1/P2 per participant are the decision basis) |
| stratify activation by gesture and test condition | A1 strata: participant, gesture, condition, gesture × condition, participant × gesture × condition; each with exact interval; demonstration requires the pooled lower bound ≥ 99 % **and** no participant / gesture × condition point estimate below 99 %; chi-square homogeneity flag when misses exist |
| actual external actions separate from shadow-mode predicted actions | A2 reports `actual_external` (executed, unintended) and `shadow_estimate` (predicted, unintended; labelled "NOT A2") separately; A2 can only be demonstrated with dispatcher `enabled` under a reviewed E1b gate |
| appropriate intervals when failures/actions occur | Clopper–Pearson / Garwood exact intervals at any count; sample size given failures; Poisson dispersion test across periods (stationarity flag) |
| predefined observation periods; no opportunistic stopping | results must reference a registered observation plan (`gesture-os/e1-observation-plan@1`, plan_id + SHA256 of the file); blocks/periods started before registration or absent from the plan are excluded and listed; any registered block/period incomplete → gate NOT demonstrated; events from incomplete or unregistered periods still count, their hours do not |
| ≤ 200 ms feedback, p95 and outliers | A5: p95 with order-statistic interval; every value > 200 ms listed (participant, index) plus the five largest values |
| ≤ 100 ms receiver-side safe stop, report any failure | A6 is a census: every detected clutch release needs a receiver-side stop ≤ 100 ms; a release without a stop is a failure; failures listed; `measured_at` must be `receiver` |
| keep ActionDispatcher disabled; no external actions before a reviewed E1b gate | integrity errors: executed actions while `disabled`/`dry_run`; `enabled` without an E1b gate reference; plan hash or frozen `interaction_config_id` mismatch. Any integrity error → nothing demonstrated. `ActionDispatcher(mode='enabled')` itself raises `PermissionError` without a human-signed E1b gate record (`safeguards.e1b_permitted`) |

## Assumptions to be confirmed by the architect / owner

1. Two-sided 95 % intervals (as in the directive's 368 / 29.5 figures). One-sided bounds would need 299 attempts / 24 h.
2. The stratum consistency rule for A1 (no participant or gesture × condition point estimate below 99 %). This is
   stricter than the pooled bound alone and is PROPOSED.
3. Events in incomplete or unregistered periods count against A2, but their hours do not (conservative). This is PROPOSED.
4. A4 is not demonstrable in shadow mode, because no local action executes. A5 and A6 are measurable in any mode.

## Example: what can be demonstrated in each phase

| phase | dispatcher | A1 | A2 | A4 | A5 | A6 |
|---|---|---|---|---|---|---|
| E1a (bench/phantom) | disabled | – | – | – | software path only | dispatch-side only (not receiver) |
| E1b before the E1b gate | disabled / dry_run | yes (activation does not need external actions) | shadow estimate only | no | yes | yes, if a receiver is in the loop |
| E1b after a reviewed E1b gate | enabled (allow-list) | yes | yes, with a registered plan of ≥ 29.5 h event-free | yes | yes | yes |
