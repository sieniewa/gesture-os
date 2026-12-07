# Clustered confidence bounds: status and proposed pre-registered analysis (M14a, audit finding D)

**Status 2026-12-07:**

- The revision-5 U1 and P2 participant-aware intervals in `gesture_os/sensing/gates_v2.py` are **APPROXIMATE**.
- Their coverage for clustered data has not been demonstrated.
- No participant data exists. Nothing here is a result.

## 1. What the code does today (finding confirmed)

| gate | function | interval |
|---|---|---|
| U1 screening | `_u1_rev5` | one-sided 95 % Clopper-Pearson upper bound on `(K/deff, N/deff)` |
| P2 population-pooled | `_p2_rev5` (`participant_aware_pooled`) | two-sided 95 % Clopper-Pearson on `(k/deff, n/deff)`, using the larger of the participant and participant × session design effects |

How the U1 inputs are formed:

- clusters are participant × session;
- `deff = 1 + (m − 1) · max(ICC_observed, icc_floor)`;
- `m` is the size-weighted mean cluster size.

In both gates the design effect is the Kish design effect, and the ICC comes from a one-way ANOVA (`_design_effect`).

**Why this is an approximation, not an exact interval:**

1. Clopper-Pearson guarantees at least nominal coverage only for independent Bernoulli trials. Dividing both counts by a
   design effect produces non-integer "effective" counts. That is a moment-matching approximation, not an exact model of
   clustered binary data.
2. The ICC is estimated, or replaced by the registered floor. Its uncertainty is not propagated into the bound. With few
   clusters the ANOVA estimator is noisy and truncated at 0.
3. With zero or very few events the ICC is not estimable at all, so the registered floor alone sets the design effect.
   Coverage then holds only if the true ICC is at or below the floor. The revision-5 plan already lists this as an
   assumption.
4. The P2 interval used the word "conservative" in its method text. That has not been shown, so the word is removed from
   the new report version.

## 2. Change made (labels only, versioned)

**What is added:**

- `CLUSTERED_INTERVAL_STATUS`: `status: APPROXIMATE`, `coverage_demonstrated: false`, the three reasons above, and a usage
  rule.
- That status is attached as `interval_method` to the U1 output and the P2 participant-aware output.
- The P2 method text now says "APPROXIMATE, coverage not demonstrated" instead of "conservative".

**What is unchanged:**

- Every number is computed exactly as before.
- Revisions 1–4 are untouched.

**Report versions:**

- Revision-5 reports are now `gesture-os/e1-gate-report@7`; `@6` is retired.
- No `@6` report was ever stored (there is no participant data), so no historical report is altered.

## 3. Proposed analysis for real participant data (revision 6, for registration; PROPOSED)

**Architect review, 2026-12-07:**

- The research direction is approved.
- Beta-binomial and logit-normal mixed models are **candidates**, not approved primary acceptance methods.
- Implementation and the coverage simulation are **deferred** until the actual E1 design is ready. Nothing is implemented now.

The analysis must be registered **before** any acceptance data, together with the coverage study in §4 for the registered
design.

| item | U1 (rare unintended commands, one-sided) | P2 (accuracy after re-donning, pooled) |
|---|---|---|
| unit of analysis | armed unknown episode, clustered in participant × session within participant | evaluation trial, clustered in session within participant |
| candidate primary model (not approved) | beta-binomial (participant random effect), profile-likelihood one-sided upper bound on the population mean rate | logit-normal GLMM with participant and session random intercepts; population-average accuracy with a profile-likelihood or parametric-bootstrap interval |
| zero-event rule | upper bound from the beta-binomial with the registered ICC floor as a sensitivity bound; the floor is justified from pilot or literature values, not chosen after the data | not applicable (high accuracy, but the same floor logic applies if a participant has no errors) |
| robustness (registered) | (a) current Kish/Clopper-Pearson approximation; (b) cluster bootstrap over participants (only with ≥ 15 participants) | (a) current approximation; (b) cluster bootstrap over participants; (c) GEE with a small-sample-corrected sandwich estimator (Mancl–DeRouen) |
| decision rule | demonstrated only if the primary bound and every registered robustness bound meet the target | as U1 |
| reporting | per participant, per session and per category counts; ICC estimate with its interval; all bounds | per participant and per session; worst cases; all bounds |

**Why these models:**

- Beta-binomial and logit-normal models describe the between-participant spread explicitly.
- The robustness set makes the conclusion independent of one modelling choice.
- Requiring every registered bound to meet the target keeps the claim from depending on the most favourable method.

### Evaluation requirements for any revision-6 method (architect review)

Before a method can be registered as primary, the evaluation must cover:

1. **Nested dependence:** participant and session-within-participant; the episode or trial is never treated as independent.
2. **Zero-event inference:** the upper confidence bound when no unintended command is observed. State whether it relies on a
   registered ICC floor, and report the floor's failure region.
3. **Boundary cases and identifiability:** variance components at or near zero, all-success or all-failure participants, too
   few clusters to estimate a random effect. Each with a registered fallback, never chosen after the data.
4. **Participant heterogeneity:** between-participant spread reported with its interval. The pooled claim supports only the
   tested population mixture.
5. **Model misspecification:** data generated from a different model (e.g. logit-normal with session effects analysed as
   beta-binomial).
6. **Coverage under the registered sampling design:** the actual participant, session and episode counts, including
   unbalanced sizes.
7. **Monte Carlo uncertainty of the simulated coverage:** report the Monte-Carlo standard error per cell and use it in the
   acceptance rule.

Historical results stay reproducible. The revision-5 U1/P2 clustered intervals stay labelled APPROXIMATE.

## 4. Proposed coverage-validation study (to run before registering a design; not run)

**Purpose:** check, for the design actually registered, that each method's one-sided (U1) or two-sided (P2) 95 % interval
covers the true population value at least at the nominal rate.

**Simulation grid (registered in advance):**

- participants: 5, 8, 12, 20, 30;
- sessions per participant: 1, 2, 4;
- episodes or trials per session: 10, 30, 60, plus unbalanced sizes drawn from the registered plan;
- true rate: U1 0.1 %, 0.5 %, 1 %, 2 %; P2 accuracy 85 %, 90 %, 95 %;
- ICC: 0, 0.01, 0.05, 0.1, 0.2;
- data-generating models: beta-binomial, and logit-normal with session effects. The second is a deliberate mismatch for
  the beta-binomial analysis.

**Procedure and metrics:**

- At least 10,000 replications per cell. The Monte-Carlo standard error of a 95 % coverage estimate is then about 0.2
  percentage points. It is reported per cell.
- Metrics: coverage, one-sided non-coverage, median interval width, and probability of "demonstrated" at the target and at
  the true value.

**Acceptance:**

- A method may be used as the primary method only where its coverage is ≥ 94.5 % in every cell plausible for the
  registered design, with the Monte-Carlo standard error taken into account: the lower 95 % Monte-Carlo bound of the
  estimated coverage must be ≥ 94.5 %.
- Cells where the true ICC exceeds the registered floor are reported as the floor's failure region.
- The study code, seeds and outputs are versioned and labelled R0 (synthetic). It validates a statistical method and says
  nothing about Gesture OS performance.

**Scope:**

- This is a methods simulation, not a sensing or recognition benchmark. It uses no GRABMyo or other EMG data.
- It is proposed for the owner and architect to authorize when an E1 observation plan is about to be registered.
- It is not run now, in line with "no new simulated benchmark unless required".
