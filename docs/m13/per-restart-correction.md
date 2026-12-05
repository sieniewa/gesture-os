# Per-restart inter-chip correction: research evaluator (M13 §2, optional)

**This is not hardware evidence.**

- No PiEEG-16 has been measured, so nothing is known yet about its clock topology or restart phase.
- This document describes a decision procedure that is ready for real logic-analyser records.
- Its tests (`python/tests/test_m13_per_restart.py`, 3) use generated DRDY edges and are R0 software checks only.

**Directive:** per-restart timing correction is authorized as research, not as automatic acceptance. Changing board clock
wiring needs a separate reviewed engineering decision; this evaluator assumes no change.

## When it applies

It applies only when `sync_assessment` returns `COMMON_CLOCK_PHASE_VARIES` at a rate: the conversion clocks agree, but the
inter-chip phase changes at every restart. This is the case the PiEEG-core source suggests if the clocks are shared
(CLK_EN = 0 on both chips, separate START opcodes; M12 `timing-sync.md`).

| sync verdict | evaluator status |
|---|---|
| SEPARATE_CLOCKS | **FAIL_SYNC_GATE**: independently drifting clocks; investigate an alternative (F3 single chip, reduced scope; F4 borrowed research system) |
| SYNCHRONIZED | NOT_APPLICABLE: the constant-skew path (BG14) applies |
| INDETERMINATE / NOT_MEASURED | NOT_PROPOSABLE |
| COMMON_CLOCK_PHASE_VARIES | criteria 1–8 below |

## Criteria (directive §2, items 1–8)

`gesture_os.rt.sync.per_restart_assessment(fs, sync_rate, clock_verification, restarts)`

| # | directive | evaluator check |
|---|---|---|
| 1 | verify a shared conversion clock independently | `clock_verification.verified` by schematic, probe or the supplier's written answer (R2), with an evidence reference. The DRDY frequency comparison alone does not count |
| 2 | phase across ≥ 3 independent restarts and sustained recordings | ≥ 3 restarts, each ≥ 600 s (PROPOSED sustained length) |
| 3 | distinguish ADC sampling offset from SPI readout delay | the offset comes from DRDY edges only. Each chip-B read time (CS low) is recorded and reported as the readout delay, which never enters the correction |
| 4 | do DRDY edges reliably determine the offset? | the phases estimated from the first and second halves agree within 20 µs |
| 5 | offset uncertainty | p99 of the per-sample deviation from the restart's phase ≤ 50 µs |
| 6 | within-recording stability | drift over the recording ≤ 20 µs |
| 7 | test on data independent from calibration | inter-chip delays measured from a common test signal on segments not used for the estimate; residual p99 ≤ 50 µs |
| 8 | preserve uncorrected timestamps and raw values | both flagged as preserved; sample indices present with no gaps, duplicates or reversals |

**Output and approval:**

- If every criterion holds, the output is **PROPOSE_FOR_APPROVAL**; otherwise NOT_PROPOSABLE with the failed criteria listed.
- `applied` is always `False`.
- A proposal goes to the architect and owner. The directive's approval conditions are: clock relationship established; offset
  observable; residual ≤ 50 µs p99; stable under sustained acquisition; no samples or dropouts concealed.

## Inputs needed from the bench (H1)

For each rate (1 and 2 kHz) and each of ≥ 3 restarts:

- a sustained logic-analyser record (≥ 600 s) of both DRDY lines plus chip-B CS;
- the sample index stream;
- a common test signal into both chips, giving the validation delays;
- the written or probed clock topology (R2 question 2).

The analyser must pass LA0 and resolve the real SPI clock (`docs/reports/m12-logic-analyser-requirements.md`). Test-point
access must be confirmed (R2/R3) before any analyser is bought.
