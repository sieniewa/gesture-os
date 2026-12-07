# M14a: independent audit fixes (index)

**Directive:** "Gesture OS — Independent Audit Findings and Next Engineering Action".

**Status 2026-12-07:**

- **Software only, evidence level R0.** This is **not** a physical milestone and changes no gate state.
- No hardware purchased or borrowed. No written vendor quotations. No physical acquisition measurements.
- No independent electrical-safety review. No human sEMG recordings. Human body contact remains prohibited.
- External action dispatch stays disabled. No E1b gate record exists, so `'enabled'` cannot be constructed.
- Outreach R1–R4: all **DRAFT**. The owner handles R1/R2/R4. Engineering sends nothing.
- The tests show software behaviour on synthetic inputs. They do **not** demonstrate physical safe-stop timing.

| finding | verdict | document | code |
|---|---|---|---|
| A. invalid acquisition entered decisions | confirmed; fixed (fail closed) | `runtime-safety.md` §A | `rt/continuity.py` (new), `rt/pipeline.py`, `rt/streams.py`, `rt/decision.py`, `rt/interaction.py` |
| B. watchdog depended on incoming decisions | confirmed; fixed (host-clock supervisor) | `runtime-safety.md` §B | `rt/supervisor.py` (new) |
| C. dispatcher could be bypassed in a future enabled mode | confirmed; fixed (final C1 boundary bound to the reviewed configuration) | `runtime-safety.md` §C | `rt/actions.py`, `rt/bounded.py` |
| D. revision-5 clustered intervals presented as reliable | qualified: values kept, labelled APPROXIMATE, report `@7`; revision-6 analysis and coverage study proposed, not run | `clustered-intervals.md` | `sensing/gates_v2.py` |
| E. PR ancestry and stale statements | confirmed linear stack #12–#19, M7 separate; README model version fixed | `integration-strategy.md` | `README.md`, `CLAUDE.md` |
| F. physical execution stays the priority | unchanged: next engineering work is G1a phantom-bench acquisition once hardware information arrives | `../m14/physical-milestone.md` | – |

**Architect review (2026-12-07): conditionally accepted.** Targeted corrections (same PR):

- the supervisor's single send pathway and receiver acknowledgements;
- malformed acquisition input fails closed;
- the live entry point is forced onto `LIVE_POLICY`;
- fault evidence goes to the session event log;
- authorization-scope and revision-6 notes;
- the integration checklist.

Details: `runtime-safety.md` ("Review corrections"), `clustered-intervals.md` §3, `integration-checklist.md`; handoff
`docs/handoffs/2026-12-07-M14a-review-corrections.md`.

**Gate state (unchanged by M14a):**

- H0 OPEN, 9 items open.
- H1 BLOCKED, H2 BLOCKED.
- H3/H4, body contact and external actions: NO-GO.

```bash
cd python
python -m pytest -q tests/test_m14a_fail_closed.py tests/test_m14a_dispatch_boundary.py tests/test_m14a_stats_labels.py tests/test_m14a_review_corrections.py
python -m pytest -q tests/test_m14_layering.py   # the supervisor stays in the sensor-agnostic interaction layer
```
