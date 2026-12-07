# Engineering handoff — M14a: independent audit fixes (2026-12-07)

**Scope:**

- **Branch:** `m14a-fail-closed-audit`, stacked on `m14-vision-physical` (PR sieniewa/gesture-os#19). One PR.
- **This is not a physical milestone.** Software only, evidence level R0. It changes no gate state.
- **Unchanged:**
  - no hardware purchased or borrowed; no written vendor quotations; no physical acquisition measurements;
  - no independent electrical-safety review; no human sEMG recordings; human body contact prohibited;
  - external action dispatch disabled; no E1b gate record exists;
  - outreach R1–R4 all **DRAFT**; the owner handles R1/R2/R4; no new outreach drafts were written.
- **Index:** `docs/m14a/README.md`.

## 1. Findings: confirmed, disproved or qualified

| finding | verdict | evidence in the code before M14a |
|---|---|---|
| A. invalid acquisition can enter decisions | **confirmed** | `Pipeline.process` filtered and windowed every block as it arrived. Missing, repeated or late blocks, timestamp jumps and bad electrodes went straight into the analysis windows. `RingBuffer` only counted sequence gaps. `WindowDecision` had no way to say "no usable observation". |
| B. the watchdog depends on incoming decisions | **confirmed, with one qualification** | The `InteractionManager` arm timeout ran only inside `update(decision)`. `C1Guard.tick(t_device_ns)` was documented as callable periodically, but it measured gaps in **device** time, which stops when acquisition freezes, and nothing except `update` called it. In practice nothing timed out when decisions stopped. No STOP acknowledgement was tracked. |
| C. a future enabled dispatcher could bypass C1 | **confirmed** | `require_bounded` was optional and checked only name, unit and cap. `'enabled'` checked only that the gate's `interaction_config_id` string matched. Nothing tied the gate to the configuration actually running, and the dispatcher did not check one action per activation, rate limits, target sessions or a kill switch itself. |
| D. revision-5 clustered intervals are not exact | **qualified** | The code does what revision 5 documents: Kish design effect and Clopper-Pearson on effective counts. That is a moment-matching **approximation**. Its coverage has not been demonstrated, and the P2 text called it "conservative" without evidence. Not a computational bug, so the values are kept and only the label changes. |
| E. PR ancestry; stale statements | **confirmed** | Linear stack `main ⊂ #12 ⊂ … ⊂ #19`; M7 (#11) separate. README said model 0.4.0; `spec/hand_model.json` is 0.5.0. CLAUDE.md lacked the M14a modules. |
| F. physical execution is the priority | **agreed** | No change to H-gates or outreach. The next engineering work is G1a phantom-bench acquisition once hardware information arrives. |

## 2. Files, functions and reproducible tests

| area | files / functions |
|---|---|
| A | new `rt/continuity.py` (`ContinuityPolicy`, `LIVE_POLICY`, `ContinuityMonitor.check/reconnect`); `rt/streams.py` (`Block.quality`); `rt/decision.py` (`WindowDecision.valid`, `.fault`); `rt/pipeline.py` (`StreamingFilter.settle_samples/reset`, `Pipeline(continuity=…)`, `recovery_s`, `reconnect`); `rt/interaction.py` (`InteractionManager._invalid_decision`); `rt/bounded.py` (event map) |
| B | new `rt/supervisor.py` (`SupervisorConfig`, `Supervisor.note_block/update/sent/acknowledge/check/kill/operator_reset/start/stop`) |
| C | `rt/actions.py` (`TargetSession`, `ActionDispatcher(c1_policy=…, interaction_config=…)`, `_boundary`, `open_session`, `kill`, `clear_kill`); `rt/bounded.py` (`c1_config_fingerprint`) |
| D | `sensing/gates_v2.py` (`CLUSTERED_INTERVAL_STATUS`, `REPORT_SCHEMA_R5_1` = `@7`, `interval_method` on U1 and P2 participant-aware) |
| E | `README.md`, `CLAUDE.md`, `ROADMAP.md`, `docs/DECISIONS.md`, `CHANGELOG.md`, `docs/m14a/integration-strategy.md` |

**Reproduce:**

```bash
cd python
python -m pytest -q tests/test_m14a_fail_closed.py tests/test_m14a_dispatch_boundary.py tests/test_m14a_stats_labels.py
python -m pytest -q
python tools/gen_fixtures.py --check
```

## 3. Minimal changes (one PR)

- **Behaviour on clean data is unchanged.** A clean, contiguous stream gives identical decisions; replay data without a
  quality record is accepted by the default policy.
- **Live sessions must use `LIVE_POLICY`**, under which unknown signal quality fails closed and the stream start counts as
  a recovery interval.
- **Recovery interval:** filter settle (207 samples = 0.104 s at 2 kHz, 20–450 Hz, order 4) + one 0.2 s window =
  0.304 s (`Pipeline.recovery_s`). Every fault also emits one invalid decision immediately.
- **No interpolation, no fabricated samples.** Raw blocks are still recorded as received. The recording schema
  (`emg-session@2`) is unchanged; persisting quality records waits for `emg-session@3` (ADR-001 Q1).
- **One justified migration:** the unbounded `'enabled'` dispatcher path is now refused (`PermissionError`). It was never
  usable, because no reviewed gate exists. `'disabled'`, `'dry_run'` and the M13 `require_bounded` path are unchanged.
  Two older tests now assert the refusal.
- **Statistics:** labels only, values unchanged, report version `@7`; revisions 1–4 untouched; no `@6` report was ever
  stored, so no historical report changes. No new GRABMyo study, and the coverage study is proposed, not run.
- **Supervisor deadlines are PROPOSED** (acquisition 0.25 s, decision 0.25 s, acknowledgement 0.1 s).

## 4. New fault-injection tests and CI

**New tests: 32, all passing.**

- `test_m14a_fail_closed.py` (20):
  - continuity: missing block, sample gaps between and inside blocks, timestamp jump, duplicate, out-of-order, reconnect,
    counter restart, bad / unknown / non-finite quality, irregular timestamps;
  - propagation: pending command cancelled and never completed after recovery; activation hold and quiet period restart;
    continuous control stopped; end-to-end gap through the pipeline;
  - supervisor: acquisition freeze, decoder freeze, invalid decisions, stale backlog, lost STOP ack latched until operator
    reset, receiver timeout, a real thread disarming on the host clock, kill switch never re-arming.
- `test_m14a_dispatch_boundary.py` (10): fingerprint sensitivity; enabled binding; session and handler requirements;
  allowlist, bounds, units, directions; one per activation; rate limits; session permission and expiry; kill switch and
  stops; failing handler; guard + boundary together; legacy paths unchanged.
- `test_m14a_stats_labels.py` (2): APPROXIMATE labels, unchanged values, `@7`, revision 4 untouched.

**Local results:**

- `python -m pytest -q`: **691 passed** (659 before + 32 new).
- `python tools/gen_fixtures.py --check`: passed.
- Web code is unchanged; CI runs the web suite.

**CI:** green on push and pull_request (section 9).

## 5. Risks that cannot be tested without hardware

- **Real adapter fault modes:** which quality fields the PiEEG path actually provides, and how drops, duplicates and
  restarts look on the wire. The monitor handles the generic cases; the adapter mapping is untested.
- **Quality is not persisted** until `emg-session@3`. Replay of a real session cannot reproduce a live quality fault.
- **Receiver-side stop latency (A6)** and the time from a fault to the receiver actually stopping. The software only shows
  that a disarm and a STOP are issued.
- **Supervisor thread jitter** under real CPU load, on the real host, with real I/O. The tests use a fake clock plus one
  real-thread test with generous margins.
- **Deadlines are PROPOSED.** They must be set from measured block intervals, decoder latency and receiver round-trip.
- **Inter-chip timing** (BG7b/BG14, LA0) is still unmeasured.
- **Clustered-interval coverage** is unknown until the proposed study runs for a registered design.

## 6. PR integration strategy (no automatic merges)

`docs/m14a/integration-strategy.md`.

1. Merge #12 → `main`, then retarget and merge #13 … #19 and this PR in order, **with merge commits** (no squash, no
   rebase), waiting for CI after each retarget.
   - *Alternative with the same final tree:* retarget the top PR to `main`, merge once, close #12–#18 as included.
2. Reconcile M7 (#11) once afterwards. A trial merge shows conflicts only in `CHANGELOG.md`, `CLAUDE.md`,
   `docs/DECISIONS.md` and `spec/datasets.json` (M7 re-serialised it with literal Unicode). No code overlaps.
3. Nothing is merged or pushed to `main` without the owner's explicit approval.

## 7. Gate state (unchanged)

| gate | state |
|---|---|
| H0 procurement / information | **OPEN**, 9 items: loan, quotes, revision, clock_topology, test_points, substitution, reviewer_pathway, logic_analyser, owner_cost_review |
| H1 phantom bench | **BLOCKED** by H0 |
| H2 independent review / body contact | **BLOCKED**; body contact NO-GO |
| H3 / H4 | NO-GO |
| external actions (E1b) | NO-GO; no reviewed gate record |
| confirmed cost | none (no verified written quote) |

## 8. Owner actions and information needed from replies

**Owner actions:**

1. Send R1 (lab), R2 (PiEEG supplier) and R4 (safety reviewer) from `docs/m14/outreach.md`. Then record each as SENT with
   evidence (`python tools/m13_outreach.py record …`).
2. Decide on the integration order above and approve merges one at a time.
3. Optionally, with the architect: confirm or change the PROPOSED supervisor deadlines, and the proposed revision-6
   analysis and coverage study (`docs/m14a/clustered-intervals.md`).

**Information needed from the replies:**

- **R2 PiEEG supplier:**
  - exact board revision and schematic;
  - clock topology: oscillator, CLK pins, CLKSEL, CLK_EN;
  - START wiring;
  - accessible test points for DRDY, CS, START, SCLK;
  - acquisition software and the decode scale;
  - documented protection and isolation limitations;
  - software licence;
  - an itemized written quote including shipping and taxes.
- **R1 laboratory:** system model, channel count, sampling rate, sync/trigger outputs, loan or bench-access terms, possible
  dates.
- **R4 reviewer:** willingness to do a design review or pre-assessment of the battery-only rig, including PiEEG-16 patient
  isolation (S12.1) and the REF/BIAS and current paths; qualifications; fee; lead time.

**When the R2 answers arrive:** G1a phantom-bench acquisition planning (`tools/m11_bench_run.py`,
`tools/m12_timing_sequence.py`) for that exact revision, including mapping the real adapter's quality fields to
`Block.quality`.

## 9. CI

PR sieniewa/gesture-os#20 (`m14a-fail-closed-audit` → `m14-vision-physical`), commit e3640d2:

| run | python job (pytest, fixture check) | web job (npm ci, typecheck, vitest, build) |
|---|---|---|
| push (run 47916923919) | success | success |
| pull_request (run 47916972147) | success | success |

The follow-up commit with this record changes documentation only.
