# Engineering handoff — M14a review corrections (2026-12-07)

**Scope:**

- **Directive:** "Gesture OS — M14a Independent Review and Final Pre-Bench Decisions". M14a was conditionally accepted.
- **Branch:** same PR, sieniewa/gesture-os#20 (`m14a-fail-closed-audit` → `m14-vision-physical`).
- **This is not a milestone.** Software only (R0), targeted corrections only.
- **Unchanged:**
  - no hardware evidence; no gate opened; nothing sent, purchased, borrowed, measured or worn;
  - external commands NO-GO; human contact NO-GO;
  - outreach R1–R4 all DRAFT.

## 1. Response to the remaining code-review observations

| observation | response |
|---|---|
| A. `Supervisor.sent()` is manual, not called by `_emit()` | **Confirmed and fixed.** `_send` is now the only call to `dispatch`. With `receiver_id` set, every action, continuous start and STOP is registered automatically **before** dispatch with a never-reused token on `Command.ack_token`, and `sent()` is removed. The dispatcher returns its outcome, so "transport accepted" (`executed`) is distinct from the receiver's confirmation (`acknowledge(token, receiver_id, outcome)`), and nothing-sent outcomes expect no acknowledgement. Wrong receiver or mismatched outcome latches; stale, repeated, unknown or previous-epoch tokens are rejected. Dispatch exceptions, handler errors and undeliverable STOPs latch. A supervision-thread exception latches, stops the thread and blocks `operator_reset` (a new Supervisor is needed). Every latched receiver fault needs `operator_reset(by)`. A missing STOP acknowledgement is reported as `stop unconfirmed` (`stop_status = UNCONFIRMED`), never as stopped. **C0 is not implemented.** Its prerequisite (a receiver-enforced lease or an independent safe-stop path) is documented. |
| B. continuity edge cases | **Confirmed. Several inputs could raise or slip through, and are now fixed.** A non-dict quality record raised `AttributeError`. A non-positive rate produced garbage timestamps. Malformed timestamp or sample-counter arrays were silently cast. An adapter that never sets `Block.seq` had every block dropped as "duplicate" (fail-silent, misleading). All of these are now `invalid` faults with their evidence source and never raise: quality schema, rate, empty block, shapes, non-numeric samples, counters, timestamps, and a stalled or malformed block counter. Live entry point: no live adapter exists yet, so the guard is structural. `Pipeline(live=True)` forces `LIVE_POLICY` and an event sink; decisions carry `acquisition`; the Supervisor latches on anything not `"live"`. Stale decoder backlogs are dropped by host decision time; device time may restart after a reconnect. Nothing is reconstructed or interpolated. |
| C. runtime authorization scope | **Agreed; documentation only.** The C1 boundary is kept. The E1b checker is now documented, in code and docs, as an administrative gate, not proof of a human signature. The required future deployment record is listed: receiver and target permissions, configuration fingerprint, C1 policy, supervisor, reviewed handler, safety evidence. Nothing new was built. |
| D. statistical methodology | **Agreed; documentation only.** Revision 5 stays APPROXIMATE and reproducible. The mixed models are now labelled candidates. The seven evaluation requirements are listed, and the Monte-Carlo uncertainty now enters the acceptance rule. Implementation and simulation are deferred until the E1 design is ready. |
| Decision 6: no `emg-session@3` | **Implemented without a storage change.** Faults go to the existing `events.jsonl` (`acquisition_fault`, `supervisor`) with evidence source, block and sample references, observed and expected timestamps and counters, and the adapter's quality record. `SessionRecorder.write_or_log` logs blocks that cannot be stored (`unrecordable_block`). |
| Decision 3: recovery | Already computed, never hard-coded. A test now checks recomputation at 1 kHz and with a 0.1 s window. 304 ms is documented as valid only for the 2 kHz / 20–450 Hz order 4 / 0.2 s configuration. |

## 2. Targeted corrections and their tests

| file | change |
|---|---|
| `rt/supervisor.py` | send pathway, acknowledgements, latches, thread-error handling, stale and non-live decision refusal, `event_sink` |
| `rt/actions.py` | `dispatch` returns its outcome; the log carries `ack_token` |
| `rt/interaction.py` | `Command.ack_token` |
| `rt/continuity.py` | malformed-input checks, evidence per fault, full fault records, `REPLAY_POLICY`, `live_strength` |
| `rt/pipeline.py` | `live` / `events`, rate, window and hop validation, fault events, `acquisition` stamping |
| `rt/decision.py` | `WindowDecision.acquisition` |
| `rt/recorder.py` | `write_or_log` |
| `rt/e1b_gate.py` | docstring only |

**Tests:**

- New file `tests/test_m14a_review_corrections.py`: 32 tests, all passing. 20 malformed-block cases plus 12 for the
  acknowledgement path, live entry point, event log, recovery recomputation, thread and interaction errors, stale decisions
  and dispatcher outcomes.
- Migrated in `test_m14a_fail_closed.py`:
  - supervisor tests now use live-stamped decisions and automatic tokens;
  - one fixture corrected: an "in-block gap" built with one counter too few is now, correctly, `sample_seq_malformed`;
  - one assertion checks a subset of the richer fault record.

## 3. CI status

- **Local:** `python -m pytest -q`: **723 passed** (691 + 32). `python tools/gen_fixtures.py --check`: passed. Web code
  unchanged.
- **Self-tests (R0, not evidence):** `tools/m11_bench_run.py selftest` and `tools/m12_timing_sequence.py selftest` both
  pass.
- **CI on PR #20:** green on push and pull_request for bf5d0b5 (section 7).

## 4. Integration checklist (nothing merged)

`docs/m14a/integration-checklist.md`:

- the ordered steps #12 → #20 (review, retarget to `main`, green CI, merge commit, green `main`, record);
- the separate M7 plan, including the semantic `spec/datasets.json` reconciliation.

**Blocker found:**

- CI on #12 (M8) alone is **red**: a known float-noise fixture flake (about 1.5e-8 rad in acos-derived angles).
- Its fix, commit 77052fc (a tolerance in `tools/fixture_compare.py`), is only on M9 and above.
- **Recommended:** with the owner's authorization, add that single hunk to `m8-sensing-feasibility` (identical file, applies
  cleanly, no rewrite), then merge bottom-up.

## 5. H0 blockers and owner actions

**Gate state:**

- H0 OPEN; H1 BLOCKED; H2 BLOCKED; H3/H4 NO-GO; human contact NO-GO; external commands NO-GO.
- No confirmed cost (no verified written quote).

**Open H0 items (9):**

1. loan;
2. quotes;
3. revision;
4. clock_topology;
5. test_points;
6. substitution;
7. reviewer_pathway;
8. logic_analyser;
9. owner_cost_review.

**Owner actions** (`docs/m14/outreach.md`). Record each as SENT only with evidence (`python tools/m13_outreach.py record …`):

- **R2 PiEEG technical inquiry and written quote:**
  - board revision and schematic;
  - clock topology (oscillator, CLK pins, CLKSEL, CLK_EN);
  - START wiring;
  - test points DRDY/CS/START/SCLK;
  - acquisition software and decode scale;
  - protection and isolation limits;
  - licence;
  - itemized quote including shipping and taxes.
- **R1 laboratory loan or bench access:** system model, channels, sampling rate, sync/trigger outputs, terms, dates.
- **R4 independent electrical-safety reviewer:** willingness to review the battery-only rig including PiEEG-16 isolation
  (S12.1) and REF/BIAS/current paths; qualifications; fee; lead time.
- **R3 remaining equipment quotes:** only after the hardware requirements are confirmed by R2.
- **Separate acquisition authorization:** before any bench run (step 7 of `docs/m14/physical-milestone.md`).

## 6. G1a readiness summary

**Ready (software, R0):**

- **Bench plan:** T1–T14 over 4 configurations (`m11_bench_run.py plan`).
- **Capture tool:** native PiEEG capture with SCHED_FIFO enforcement and 64-bit sample counters (`bench/pieeg_capture/`).
- **Importers:** native capture and stock CSV to `emg-session@2`.
- **Analysis:** bench-gate analysis; timing sequence steps 1–8 with sync verdicts and per-restart assessment.
- **Labels:** channel-scope labels (FULL_12CH / FULL_16CH / REDUCED_SCOPE_8CH).
- **Recorder:** raw int32 counts plus timestamps and counters.
- **Fault handling:** fail-closed continuity with faults now written to the session event log.

**Missing (all external):**

- the exact board revision and clock topology;
- test-point access, which decides whether a logic analyser makes sense;
- written quotes and the owner's cost review;
- a loan or purchase of the hardware;
- the owner's acquisition authorization.

**When R2 or a laboratory replies, engineering will:**

1. evaluate the exact acquisition configuration against the H0 checklist and the sync prerequisites;
2. map the real adapter's quality fields to `Block.quality` and its counters to `seq` / `sample_seq`;
3. adapt `m11_bench_run.py plan` and the timing manifest to that hardware;
4. issue the G1a bench test plan for owner authorization.

**Unchanged:** no body contact at any point of G1a, and the phantom bench does not open H2.

**Risks still untestable without hardware:**

- receiver-side stop latency (A6);
- real adapter fault modes and quality fields;
- supervisor jitter under real load;
- PROVISIONAL deadlines versus measured block, decoder and receiver timing;
- inter-chip timing.

## 7. CI on PR #20

Commit bf5d0b5:

| run | python job (pytest, fixture check) | web job (npm ci, typecheck, vitest, build) |
|---|---|---|
| push (run 47927463809) | success | success |
| pull_request (run 47927474015) | success | success |

The follow-up commit with this record changes documentation only.
