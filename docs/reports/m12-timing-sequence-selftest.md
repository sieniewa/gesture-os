# M12 inter-chip timing sequence: self-test on simulated captures (R0)

> **Synthetic (R0).** Simulated captures, simulated logic-analyser records (24 MS/s class) and a simulated LA0 record exercise `gesture_os/rt/sync.py:evaluate_sequence` (spec `research/m12/timing_sequence.json`, PROPOSED). Loopback p95 0.012 s is an ASSUMED stand-in for T8. **No hardware has been measured; nothing here says which regime PiEEG-16 is in.** Regenerate: `python tools/m12_timing_sequence.py selftest`.

Step statuses: PASS, FAIL, NOT_MEASURED (no verified record), BLOCKED (a prerequisite failed, so the step is not attempted), NOT_APPLICABLE (single chip).

| scenario | injected | sync verdict | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | timing pass | expected |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `synchronized_shared_clock` | common clock, START asserted on both chips at the same instant (shared START pin, probed), C5 read order | SYNCHRONIZED | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS (all eight steps) |
| `vendor_16ch_path_common_clock` | the documented pieeg-core 16-ch start-up (chip 1 started by opcode, chip 2 reset, configured and started 10.5-12.5 ms later) with an ASSUMED board-level common clock; START opcodes decoded from simulated SPI | COMMON_CLOCK_PHASE_VARIES | PASS | FAIL | PASS | PASS | FAIL | BLOCKED | FAIL | FAIL | FAIL | FAIL at step 2 (COMMON_CLOCK_PHASE_VARIES); step 6 BLOCKED; step 7 on the raw offset |
| `separate_oscillators_20ppm` | each chip on its own oscillator, chip 2 +20 ppm (illustrative; the ADS1299 oscillator tolerance was not verified here) | SEPARATE_CLOCKS | FAIL | FAIL | FAIL | FAIL | FAIL | BLOCKED | FAIL | FAIL | FAIL | FAIL at step 1 (SEPARATE_CLOCKS) |
| `no_verified_analyser` | as synchronized_shared_clock, but no LA0 instrument-acceptance record | NOT_MEASURED | n/m | n/m | n/m | n/m | PASS | BLOCKED | FAIL | FAIL | FAIL | NOT_MEASURED at step 1; no correction |
| `reduced_scope_8ch` | single chip, 8 channels, no sequence gaps | REDUCED_SCOPE_8CH | n/a | n/a | n/a | n/a | n/a | n/a | n/a | PASS | n/a | REDUCED_SCOPE_8CH: steps 1-7 NOT_APPLICABLE; never counts towards 12/16 channels |

## Vendor start-up path with a common clock (the regime the documented code suggests, if the board shares a clock)

| rate | restart | START gap µs (decoded) | predicted phase µs (gap mod T) | measured DRDY phase µs | difference µs |
|---|---|---:|---:|---:|---:|
| 1000 | 1000-C0 | 24,140.3 | 140.3 | 140.4 | 0.04 |
| 1000 | 1000-C1 | 24,154.3 | 154.3 | 154.4 | 0.04 |
| 1000 | 1000-C2 | 22,265.6 | 265.6 | 265.6 | 0.04 |
| 2000 | 2000-C0 | 12,212.3 | 212.3 | 212.3 | 0.04 |
| 2000 | 2000-C1 | 10,567.1 | 67.1 | 67.2 | 0.04 |
| 2000 | 2000-C2 | 11,720.2 | 220.2 | 220.2 | -0.00 |

- The conversion phase follows the START gap modulo the sample period, so it changes after every restart: the spread across restarts exceeds 20 µs and no constant per-rate correction is permitted (step 6 BLOCKED).
- Step 7 is then evaluated on the raw offset, which fails the 50 µs gate.
- A per-restart correction measured from DRDY edges would be a new method and is not approved (architect decision).

## Separate oscillators

- 1000 SPS: relative DRDY frequency 20.00–20.00 ppm → SEPARATE_CLOCKS.
- 2000 SPS: relative DRDY frequency 20.00–20.00 ppm → SEPARATE_CLOCKS.

## Reduced scope

- `reduced_scope_8ch`: REDUCED_SCOPE_8CH: inter-chip timing not applicable; never counts towards the 12- or 16-channel requirement.

