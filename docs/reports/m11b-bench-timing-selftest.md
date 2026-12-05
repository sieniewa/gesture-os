# M11b inter-chip timing protocol: self-test on simulated captures (R0)

> **Synthetic (R0).** Simulated PiEEG-style captures and logic-analyser records exercise the two-level timing evaluator (`gesture_os/rt/skew.py`, gates `research/m11b/bench_timing_gates.json`, PROPOSED; BG7b 50 µs provisional). The loopback p95 of 12 ms is an ASSUMED stand-in for a T8 result. **No hardware has been measured; B1 stays CANDIDATE.** Durations are shortened for simulation cost (calibration 120 s, evaluation 60 s, sustained 300 s; the bench protocol requires 1,800 s sustained).

Protocol per rate (1,000 and 2,000 SPS): 3 calibration restarts → constant skew; 2 further evaluation restarts and 1 sustained run → corrected residual. Tones 7.3 Hz (coarse, unambiguous) + 100 Hz (fine).

| scenario | injected | raw offset median µs, 1 kHz / 2 kHz (BG7, report) | calibration valid 1k / 2k | correction | BG7b worst p99 µs | BG14 failed sub-checks | timing pass | expected |
|---|---|---|---|---|---:|---|---|---|
| shared_clock_c5 | shared clock, synchronous start; pieeg-core reads chip 2 after chip 1 (C5) | 1000 / 500 | yes / yes | 1000: whole_samples 1+0.00; 2000: whole_samples 1+0.00 | 3.0 | none | PASS | PASS |
| shared_clock_c5_phase_only | as shared_clock_c5, but no logic-analyser record and no loopback (T8) result | 1000 / 500 | yes / yes | 1000: whole_samples 1+0.00; 2000: whole_samples 1+0.00 | 3.0 | e_timing_budget, f_adc_conversion_timing | FAIL | FAIL: BG14 e, f not measured |
| separate_start_offsets | shared clock, chip 2 starts at a different sub-sample instant after every restart (30-470 us) | 87–1043 / 61–447 | no / no | none permitted | 1045.2 | b_correction_validity, c_stability_restarts_rates, d_sustained, f_adc_conversion_timing | FAIL | FAIL: no valid calibration (spread), BG7b on raw |
| separate_clocks_20ppm | chip 2 on its own crystal, +20 ppm | 560–657 / 309–341 | no / no | none permitted | 1044.6 | b_correction_validity, c_stability_restarts_rates, d_sustained, f_adc_conversion_timing | FAIL | FAIL: slips, drift |
| excessive_buffering | chip-B values delivered 4 frames late at every restart (stable FIFO fault) | -3000 / -1500 | yes / yes | 1000: whole_samples -3+0.00; 2000: whole_samples -3+0.00 | 3.0 | e_timing_budget | FAIL | FAIL: BG14e excessive raw offset |
| missed_conversion_sustained | one chip-2 conversion missed (readout overrun) during each sustained run | 1000 / 500 | yes / yes | 1000: whole_samples 1+0.00; 2000: whole_samples 1+0.00 | 1001.9 | c_stability_restarts_rates, d_sustained | FAIL | FAIL: BG14 c, d slip |
| calibration_reused | evaluation runs are the calibration runs (same run ids and restarts) | 1000 / 500 | yes / yes | 1000: whole_samples 1+0.00; 2000: whole_samples 1+0.00 | 2.7 | b_correction_validity | FAIL | FAIL: BG14b not independent |

Reading the shared-clock case:

- The raw offset is exactly one sample (1,000 µs at 1 kHz, 500 µs at 2 kHz): chip 2 is read after its next DRDY edge (C5). Raw BG7 would fail; it is now reported, not gated.
- The logic-analyser record shows DRDY edges of both chips coincide (conversion offset 0.0 µs span); the phase constant is 1 paired sample -0.04 µs: the skew is a pairing (read-order) artefact, not a sampling-instant difference. Without that record (phase-only case) the same data cannot distinguish the two, and BG14f fails as not measured.
- Whole-sample realignment adds 0.0 ms latency; loopback + alignment 12 ms ≤ 50 ms.
- Common-mode residual of a software-derived cross-chip bipolar at the BG7b value: 50 Hz 0.09 %, 150 Hz 0.28 %, 450 Hz 0.84 % (at the 50 µs limit: 1.6 % at 50 Hz, 4.7 % at 150 Hz, 14 % at 450 Hz; uncorrected one-sample skew at 2 kHz: 16 %, 47 %, > 100 %).

