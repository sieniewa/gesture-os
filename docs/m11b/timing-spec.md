# M11b inter-chip timing specification: BG7, BG7b, BG14 (two-level protocol)

Status: **PROPOSED** (architect directive M11b §1). Corrected-residual limit 50 µs is **PROVISIONAL**. No hardware has been
measured. B1 (PiEEG-16) stays CANDIDATE. Machine-readable gates: `research/m11b/bench_timing_gates.json`. Evaluator:
`python/gesture_os/rt/skew.py` (`evaluate_timing`). Runner: `python tools/m11_bench_run.py timing --manifest runs.json`.
Simulated self-test (R0): `python tools/m11_bench_run.py timing-selftest` → `docs/reports/m11b-bench-timing-selftest.md`.

This replaces the M11 per-session rule "raw inter-chip skew ≤ 50 µs" for bench decisions. The M11 bench matrix and the
M11 self-test report stay unchanged as history (`analyze_session(..., timing_rules="m11")` reproduces them). The
per-session analysis now reports the raw offset (BG7) and lists BG7b and BG14 as needing this protocol.

## 1. Why a two-level protocol

pieeg-core reads chip 2 after chip 1, and after chip 2's own next DRDY edge (C5). With a shared clock and synchronous
conversions, chip-1 sample *n* is therefore stored next to chip-2 sample *n + 1*. That gives a raw offset of exactly one
sample: 500 µs at 2 kHz, 1,000 µs at 1 kHz. Separate start instants or separate clocks would instead give a sub-sample
offset, a drifting offset, or slips.

The code path cannot tell these cases apart, so **simultaneous sampling is never inferred from the read order**. The offset
is measured:

- from the phase of a common test sine on one channel of each chip (all regimes);
- from DRDY edges captured with a logic analyser (the conversion instants themselves).

## 2. The four timing layers

| layer | what it is | how it is measured | instrument | used for |
|---|---|---|---|---|
| ADC conversion timing | when each ADS1299 latches a sample (DRDY falling edge; the conversion latency is the same for both chips at the same settings) | `drdy_analysis`: conversion offset of chip-2 edges vs the nearest chip-1 edge; period error and jitter | logic analyser on DRDY1, DRDY2 (one time base) | BG14f; tells pairing artefacts from real sampling-instant differences |
| SPI readout delay | when the host clocks each chip's sample out (CS low → high) | `drdy_analysis`: per transfer, latency from the serviced DRDY edge to transfer end. *Overrun* = transfer ends after the next DRDY. *Missed* = a DRDY with no transfer. *Repeated* = two transfers on one edge | logic analyser on CS1, CS2 | BG14f; explains slips. Read order delays reads, not conversions |
| host receive timing | when a batch reaches user space (capture `batches.bin`, host monotonic ns) | `host_receive_audit`: delay vs the sequence-reconstructed timeline. Constant offset and drift are removed with a lower envelope; **excess** = host jitter | capture tool | latency budget (H18) only; not a skew measure |
| timestamp reconstruction | the sample times used downstream | `timestamp_reconstruction_check`: t = (seq − seq0)/fs exactly, monotonic, gaps visible. Never per-frame wall clock (C8) | importer | precondition for every timing analysis |

## 3. Protocol (per device configuration; rates 1,000 and 2,000 SPS)

Signal: a two-tone test signal through the phantom, 7.3 Hz plus 100 Hz (T2 already drives both). It goes to the chip-1
test channel, the chip-2 test channel and a second chip-1 channel, which forms the **within-chip control pair**.

- The 100 Hz tone gives about 14× the timing precision of 7.3 Hz. In simulation the per-window resolution was ≈ 0.7 µs with
  both tones and ≈ 13 µs with 7.3 Hz alone, which misses the 10 µs requirement.
- The 7.3 Hz tone resolves the 100 Hz ambiguity (±5 ms).

| step | runs | test | what it gives |
|---|---|---|---|
| 1. Calibration | ≥ 3 full acquisition restarts (power cycle or process restart) per rate, ≥ 120 s each | T2 | constant skew = median of the run medians, if the calibration is valid |
| 2. Logic-analyser capture | during at least one calibration run per rate | T2 + logic analyser | DRDY conversion offset; SPI readout latency, overruns, missed conversions |
| 3. Evaluation | ≥ 2 further restarts per rate, never reused for calibration | T2 | corrected residual on independent data |
| 4. Sustained | ≥ 1 run of ≥ 1,800 s per rate | T3 | slips, drift, offset change over time, corrected residual over time |
| 5. Loopback | 200 pulses | T8 | acquisition + transport latency for the budget (BG10) |

**Correction** (`apply_correction`, applied to the data, never only to the numbers):

- **Whole-sample realignment** when the sub-sample part is ≤ 10 µs: chip-2 sample *n − k* is paired with chip-1 sample *n*.
  It is causal and adds no latency for a positive offset.
- Otherwise, **whole-sample realignment plus a causal linear-interpolation fractional delay**.
- Sequence numbers decide the pairing, so a visible gap produces NaN rows, never a mis-paired sample.
- The residual is re-measured on the corrected evaluation and sustained runs.

## 4. Gates

| gate | rule | type |
|---|---|---|
| **BG7** raw offset | Per run: median, p1/p99, smoothed span, whole-sample part and sub-sample part. | report only |
| **BG7b** corrected residual | p99 \|corrected residual\| ≤ **50 µs** on every evaluation and sustained run. Without a valid independent calibration no correction is permitted, so the residual is the raw offset. | PROVISIONAL limit |
| **BG14a** raw offset determined | Every run has a per-window resolution ≤ 10 µs and ≥ 20 windows. The within-chip control pair is within ±10 µs; otherwise analog channel mismatch would be read as skew. | composite |
| **BG14b** correction validity | For each rate: ≥ 3 calibration restarts; run medians agree within 20 µs; slip-free; within-run span ≤ 20 µs. One exact device configuration throughout. Calibration run IDs **and** restarts are disjoint from evaluation. ≥ 2 evaluation restarts. | composite |
| **BG14c** stability across restarts and rates | Each evaluation median is within 20 µs of its rate's constant. Zero slips in every run. Every protocol rate is calibrated. Per-rate constants are allowed; the sub-sample part is compared across rates and reported. | composite |
| **BG14d** sustained acquisition | For each rate, ≥ 1,800 s with zero slips. First → last change ≤ 20 µs and span ≤ 20 µs. Drift **upper bound** (\|slope\| + 2 SE) projected over a 3,600 s session ≤ 20 µs. Corrected p99 ≤ 50 µs. | composite |
| **BG14e** timing budget | Raw offset ≤ 2 samples; an excessive delay fails even if stable. Alignment latency ≤ 2 ms. Loopback p95 + alignment ≤ 50 ms (H18). A fractional correction keeps chip-2 gain ≥ 0.9 at 450 Hz. | composite |
| **BG14f** ADC conversion timing | For each rate, a logic-analyser record in which phase constant = paired whole samples + DRDY conversion offset, within 20 µs. DRDY offset span ≤ 20 µs. Readout measured on both chips with zero overruns, missed or repeated reads. | composite |

A missing measurement (no logic-analyser record, no loopback result, no sustained run) is a **failure** with the reason
"not measured", never a pass. All tolerances other than the architect's 50 µs are PROPOSED engineering values.

## 5. Error budget

A bipolar derived in software from channels on chips sampling τ apart leaves a common-mode residual of 2·|sin(π f τ)| of
the common signal. That corresponds to a software-CMRR ceiling of −20·log10 of the residual.

| τ | 50 Hz (mains) | 150 Hz | 450 Hz |
|---:|---|---|---|
| 5 µs | 0.16 % (56 dB) | 0.47 % (47 dB) | 1.41 % (37 dB) |
| 20 µs | 0.63 % (44 dB) | 1.88 % (34 dB) | 5.65 % (25 dB) |
| **50 µs (BG7b)** | **1.57 % (36 dB)** | **4.71 % (27 dB)** | **14.1 % (17 dB)** |
| 100 µs | 3.14 % (30 dB) | 9.42 % (21 dB) | 28.2 % (11 dB) |
| 500 µs (raw, one sample at 2 kHz) | 15.7 % (16 dB) | 46.7 % (7 dB) | 130 % (none) |
| 1,000 µs (raw, one sample at 1 kHz) | 31.3 % (10 dB) | 90.8 % (1 dB) | 198 % (none) |

- Uncorrected, the one-sample pairing makes cross-chip bipolar derivations meaningless above a few tens of Hz.
- At the provisional 50 µs, cross-chip bipolars keep 27 dB of software CMRR at 150 Hz but only 17 dB at 450 Hz.
- Within-chip bipolars are unaffected; the layouts can prefer them.

Linear-interpolation fractional correction attenuates chip-2 content. The table gives |H| for fraction f:

| rate | f = 0.1, 450 Hz | f = 0.5, 150 Hz | f = 0.5, 450 Hz |
|---|---:|---:|---:|
| 2,000 SPS | 0.92 | 0.97 | 0.76 |
| 1,000 SPS | 0.81 | 0.89 | 0.16 |

A stable sub-sample skew larger than about 65 µs at 2 kHz (fraction > 0.13), or about 50 µs at 1 kHz, therefore cannot be
corrected by linear interpolation without failing BG14e. That case needs a decision: a higher-order fractional-delay filter
(which adds latency), or hardware synchronisation of the two chips.

## 6. Instrumentation (required for BG14f)

- A logic analyser (≥ 8 channels, ≥ 4 MS/s, one time base) on DRDY1, DRDY2, CS1 and CS2; START and SCLK are optional. It is
  connected only on the bench, with the phantom and no body contact.
- Export a transitions CSV: first column time in s, one column per signal (Saleae Logic 2 or sigrok style). Name the
  columns in the run manifest (`drdy.<rate>.mapping`).
- Low-cost 8-channel 24 MS/s USB analysers exist (listings 10–45 USD). One is a line item in the final purchase request
  (`docs/m11b/b1-min-purchase-request-final.md`), and the owner may strike it. Without one, BG14f fails as not measured.

Run manifest (`gesture-os/bench-timing-runs@1`):

```json
{"config_id": "<exact device configuration>", "f_coarse": 7.3, "f_fine": 100.0,
 "runs": [{"run_id": "2000-C0", "session": "sessions/2000-C0", "role": "calibration", "restart": "R01", "ch_a": 7, "ch_b": 15, "control": [6, 7]}],
 "loopback_p95_s": null, "loopback_source": "T8 analysis file",
 "drdy": {"2000": {"csv": "la/2000-C0.csv", "mapping": {"DRDY1": "Channel 0", "DRDY2": "Channel 1", "CS1": "Channel 2", "CS2": "Channel 3"}}}}
```

## 7. Self-test (R0, simulated)

The self-test runs seven scenarios. Each has the expected outcome:

| scenario | result |
|---|---|
| Shared clock with C5 pairing | **PASS** (raw 1,000 / 500 µs, corrected p99 3 µs) |
| Same data without a logic-analyser record or loopback | FAIL BG14e/f, not measured |
| Different sub-sample start per restart | FAIL: calibration invalid, BG7b on raw |
| Separate clock, +20 ppm | FAIL: slips, drift |
| Stable FIFO fault, −3 samples | FAIL BG14e only |
| Missed chip-2 conversion during sustained runs | FAIL BG14c/d |
| Calibration runs reused for evaluation | FAIL BG14b only |

None of this says anything about the real board. T2, T3 and T8 with the logic analyser decide which regime PiEEG-16 is in.
