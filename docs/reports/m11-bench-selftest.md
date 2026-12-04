# M11 phantom-bench self-test on simulated PiEEG captures (R0)

> **Synthetic (R0).** A simulator that mimics pieeg-core's documented behaviour fed the real capture tool (as a separate process), the importer and the analysis. It shows that each injected impairment is caught. **No hardware has been measured; nothing here is acquisition performance. B1 stays CANDIDATE.**

| case | injected | capture | seq lost | silent missing (chip 1 / 2) | duplicates | chip slips | inter-chip offset µs (span) | bad frames | channel order | gates failed |
|---|---|---|---:|---|---:|---:|---|---|---|---|
| clean_16x2000 | {} | complete | 0 | 0 / 0 | 0 | 0 | 501 (5) | [0, 0, 0] | True | BG7-skew |
| clean_12x1000 | {} | complete | 0 | 0 / 0 | 0 | 0 | 1001 (11) | [0, 0, 0] | True | BG7-skew |
| impaired_16x2000 | {"visible_lost": 51, "silent_missing": 7, "duplicate_frames": 3, "chip2_ppm": 40, "bad_frames": [1, 1]} | complete | 51 | 7 / 7 | 3 | 5 | 322 (306) | [1, 1, 0] | True | BG1a-visible-loss, BG13-duplicates, BG1b-silent-loss, BG14-chip-slip, BG7-skew, BG7b-skew-stability, BG16-bad-frames |
| unsync_chips_16x2000 | {"chip2_offset_us": 180, "chip2_ppm": 0} | complete | 0 | 0 / 0 | 0 | 0 | 181 (5) | [0, 0, 0] | True | BG7-skew |
| no_rt_16x2000 | {"rt_granted": false} | exit 3 (aborted); import refused: capture status is 'aborted': read thread is not SCH | – | – | – | – | – | – | – | with --allow-non-rt: BG7-skew, BG17-realtime |
| scale_t14_16x2000 | {"true_uv_per_count": "ads1299_gain1 (hypothesis C12)", "amp_in_uv": 1000.0} | complete | 0 | 0 / 0 | 0 | 0 | 120 (2) | [0, 0, 0] | – | BG7-skew, BG18-scale |
| decode_zero_16x2000 | {"near-zero noise": "3 uV rms"} | complete | 0 | no tone | 0 | – | – | [0, 0, 0] | – | none |
| stock_csv_16x2000 | {"uncounted_queue_drop": 100} | csv | n/a (no seq) | 100 / 100 | 0 | 0 | 500 (6) | – | True | BG1b-silent-loss, BG7-skew |

Additional checks:

- **T14 absolute scale** (simulated hypothesis: true LSB = ADS1299 gain-1 rule): implied 0.5364 µV/count, nearest candidate `ads1299_gain1`; error vs the pieeg-core scale +100.0 % → BG18 fails as intended. On hardware this test decides which scale is right.
- **Decode signature** (C13): density ratio of decoded values 0/1 vs neighbours = 2.26 with a near-zero noisy input (≈ 2 expected for the +2 negative offset); 1.99 on the large-signal record (uninformative there).
- **Stock CSV** (pieeg-server recorder): sequence audit impossible; the uncounted 100-frame queue drop is visible only through phase continuity (limit: jumps below fs/(2·f0) = 137 samples at 2 kHz with a 7.3 Hz tone are unambiguous).
- **No RT**: the capture tool refuses to record when the read thread is not SCHED_FIFO; an explicitly allowed non-RT run is labelled and fails BG17.

