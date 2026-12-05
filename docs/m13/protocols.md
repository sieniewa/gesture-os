# Pre-registration drafts: U1, A1 and P2 under statistics revision 5 (M13)

**Status: DRAFT protocols for the project owner to register.** Nothing here is registered.

- A plan counts only when the owner fills the observation plan (`gesture-os/e1-observation-plan@1`, template in
  `research/m13/e1_statistical_plan.json` → `observation_plan_template`), sets `registered_at_utc` and stores its SHA-256
  **before** any acceptance data exist.
- Data recorded before registration is excluded by the evaluator.
- These protocols apply only after H2. No person has been, or will be, recorded under them in M13.

Evaluator: `gesture_os.sensing.gates_v2.evaluate_v2` with a revision-5 plan (report `gesture-os/e1-gate-report@6`). Revision 4
(`research/m12/…`) is unchanged and still produces report `@5`. Tests: `python/tests/test_m13_stats_r5.py` (10, synthetic).

## 1. U1 unknown-episode screening (directive §3)

**What stays the same:**

- one-sided 95 % upper bound ≤ 1 % per armed unknown episode;
- screening only;
- never sufficient for external actions.

The governing requirement is ≤ 1 unintended external action per 8 h (0.125/h).

**Registration fields** (`unknown_screening`):

| field | content |
|---|---|
| `categories[]` | ≥ 3 entries `{category, family, planned_episodes, excluded_from_training_tuning_selection: true}`. Families (all three required): `deliberate_unknown_and_near_miss`, `everyday_activities`, `invalid_while_armed` |
| `planned_episodes` | ≥ 299 armed episodes overall (more when clusters are large; see the table below) |
| `icc_floor` | the ICC assumed when zero events make it unestimable. **Owner choice.** The template shows 0.05 as a PROPOSED conservative value; 0 is allowed only with a written reason |
| `background_exposure_periods[]` (top level) | continuous **unarmed** periods `{period_id, participant, activity, planned_hours, armed: false}` |

**Rules the evaluator enforces:**

- **Development use.** Held-out categories never appear in training, tuning or selection. The results declare
  `unknown_categories_used_in_development`, and any overlap fails the screen.
- **Episodes.** An episode counts only if armed and in a registered category. The outcome is binary: the episode had ≥ 1
  potential command. The total number of potential commands is reported as well.
- **Dependence.**
  - Clusters are participant × session.
  - Design effect = 1 + (m̄ − 1) · max(observed ICC, `icc_floor`).
  - The bound is computed on the effective sample.
  - At least 5 participants are required (PROPOSED engineering minimum; the directive sets none).
- **Per category.**
  - Each category's k, n and cluster-aware bound are reported.
  - A category pass is claimed only if that category alone reaches the zero-event minimum. Otherwise it is labelled
    "NO CATEGORY-SPECIFIC CLAIM: insufficient evidence".
- **Background exposure.**
  - Hours, potential commands and unintended activations are reported, each with a one-sided 95 % Poisson upper bound per
    hour.
  - Zero events need 23.97 h to bound below 0.125/h.
- **Frequency sensitivity.**
  - Armed potential commands per hour are reported at 1, 10 and 100 episodes/h, plus the background upper bound, against
    0.125/h.
  - Once measured, `measured_armed_unknown_episodes_per_hour` (from the results) is added and replaces the assumptions in the
    conclusion.
- **Co-primary.**
  - Intended-command success = completed / attempted intended commands, end to end.
  - The screen is not credited below 95 %, and not while the A1 pooled point estimate is below 95 %.

**Planning: zero-event armed episodes needed** (= 299 × design effect):

| episodes per participant-session | ICC 0 | ICC 0.01 | ICC 0.05 |
|---|---|---|---|
| 20 | 299 | 356 | 584 |
| 60 | 299 | 476 | 1,182 |
| 100 | 299 | 596 | 1,780 |

Implications:

- Many short sessions with few episodes each cost far fewer episodes than a few long sessions.
- At 100 episodes/h, even a bound of exactly 1 % means 1 potential command per hour: 8× the governing limit. The screen
  cannot license external actions on its own (the directive says the same).

## 2. A1 activation: equal-thirds controlled-test mixture (directive §5)

**Registration fields** (`a1_primary`):

- `claim: "pooled"`;
- `postures: [seated_desk, standing_neutral, arm_raised]` with `posture_weights` exactly ⅓ each;
- `arm_raised_max_interval_s`: a short, comfortable interval. The template shows 60 s; the evaluator refuses values above
  120 s (PROPOSED ceiling). Rest breaks are taken between arm-raised intervals.
- the gestures, inclusion and success definition.

**Rules:**

- The weights are frozen before acceptance data. They are controlled-test weights, not an estimate of daily life.
- Every posture is reported separately (`per_posture`). A per-posture claim needs that posture's own lower bound ≥ 99 %.

**Planning (two-sided 95 %, target 99 %):**

- Pooled with zero misses: 368 attempts, i.e. 123 per posture = 369.
- With 1 miss: 555 attempts. With 2 misses: 720 attempts.
- Per-posture claims: 368 per posture.

> "Do not assert that a 99% result under this mixture demonstrates a 99% rate during natural daily use." The report repeats
> this statement (`controlled_mixture_statement`).

## 3. P2 accuracy after re-donning (directive §4)

**Registration:** `p2_primary.claim = "population_pooled"`, `cluster = "participant_session"`, ≥ 231 trials per participant
(revision-4 planning: probability 0.82 of demonstrating at a true 95 %).

**Results:** per session, record `{session, donning, trials, correct, recalibration_s, calibration_trials}`, with calibration
trials disjoint from evaluation trials.

**Report:**

- **Participant-aware pooled interval:** Clopper-Pearson on the effective sample, using the larger Kish design effect of
  participant and participant × session clustering.
- **Each participant:** point estimate, CI and status.
- **Each donning/session:** CI and recalibration duration.
- **Variability:** between-participant and between-session SD, and both ICCs.
- **Worst cases:** the worst participant and the 3 worst sessions.
- **Below target:** participants below 90 % by point estimate and by lower bound; sessions below 90 %.
- **Sample sizes:** dataset and calibration sample sizes.
- **Recalibration:** the duration distribution against 60 s.

**Unchanged:**

- Targets: 90 % accuracy and ≤ 60 s quick recalibration.
- Participant-specific acceptance comes later and uses the revision-4 `participant_specific` claim.
- The report states: "Population-pooled feasibility does not mean every user meets the 90% target."

## 4. What the owner registers, in order

1. Fill the observation plan from the template. Choose the categories, `icc_floor`, the background periods and their hours,
   the A1 blocks (equal thirds) and the P2 trials.
2. Set `registered_at_utc`, compute the SHA-256 (`python -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" plan.json`)
   and keep the file unchanged from then on.
3. Only then (and only after H2 and the owner's body-contact authorization) record data. The dispatcher stays `disabled` or
   `dry_run`.
