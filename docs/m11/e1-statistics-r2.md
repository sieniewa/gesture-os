# E1 statistical plan, revision 2 (M11 §6)

**Status: confidence level and sidedness APPROVED (two-sided 95 %, M11 directive §6).** Gate targets and their status
(APPROVED / PROVISIONAL) are unchanged from `research/m9/acceptance_gates.json`.

- Plan: `research/m11/e1_statistical_plan.json` (`revision: 2`).
- It revises `research/m10/e1_statistical_plan.json` (revision 1). That file is not edited, so the M10 reports stay
  reproducible.
- Evaluator: `python/gesture_os/sensing/gates_v2.py`. It reads `plan["revision"]`; revision 2 writes reports with schema
  `gesture-os/e1-gate-report@3`. Revision 1 behaviour is unchanged (M10 tests).
- Tests: `python/tests/test_m11_gates_r2.py`.

No E1 data exist. Everything below is the procedure that will be applied to them.

## What changed per gate

| gate | revision 1 (M10) | revision 2 (M11) |
|---|---|---|
| A1 activation | exact binomial, pooled and per stratum | Clopper–Pearson, two-sided 95 %. **The observation plan must pre-register** `a1_consistency`: the strata, a minimum point estimate and an optional minimum lower bound per stratum. Demonstrated only if the pooled lower bound ≥ target, every registered block is complete **and** every registered stratum meets the consistency rule. A pooled pass never hides a failing stratum; strata that fail or are missing are listed (`consistency.failing_strata`, `unknown_strata`). A plan without `a1_consistency` cannot demonstrate A1 |
| A2 unintended actions | exact Poisson. An incomplete period voided the demonstration | Exact Poisson (Garwood), two-sided 95 %. **Every event is counted**, wherever it occurs (incomplete and unregistered periods included). **Primary denominator** = DISARMED/monitored hours in valid, complete, pre-registered periods. **Incomplete periods** are reported separately with their stop reasons. A **partial-exposure sensitivity** adds their hours (labelled as a sensitivity, never the primary result). Only registered periods that never started block the demonstration. The report states that independence and stationarity are **assumed by the interval, not inferred** from the data. Actual and shadow actions are evaluated separately (actual = 0 by construction while the dispatcher is not `enabled`) |
| A4 action latency | p95 order-statistic bound | Unchanged bound. **NOT DEMONSTRABLE in shadow mode** (needs dispatcher `enabled` under a reviewed E1b gate). Inference, dispatch scheduling and simulated transport are reported as separate components (`latency.action_components`), with the full distribution |
| A5 feedback latency | p95 order-statistic bound | Unchanged target (p95 ≤ 200 ms). The full distribution (quantiles, 25 ms histogram) and **every outlier** above the target are listed |
| A6 safe stop | census | End-to-end, **receiver side**: every detected clutch release needs a stop confirmed on the receiver within 100 ms. Missing confirmations and deadline exceedances are counted and listed separately; a missing confirmation is a failure, not missing data. A decision-side measurement cannot demonstrate A6 |

## Stopping rule (revision 2)

- Blocks and periods run to their registered size.
- A1: an incomplete registered block means NOT DEMONSTRATED for that plan.
- A2: exposure comes only from valid, complete, pre-registered periods.
  - Incomplete periods are reported with stop reasons and enter only the sensitivity.
  - Events in any period count against the gate.
- Plans are never edited after registration; a new attempt needs a new plan.

## What the replay studies can and cannot feed into this plan

- The M11 replay rates (activation, rejection, calibration) are R0/replay numbers. They are **not** A1/A2 observations and
  never enter a gate report.
- They provide starting configurations and the strata to pre-register (posture, activity category, re-donning condition).
