# M10 E1a bench-analysis self-test on synthetic sessions (R0)

> **Synthetic (R0).** Verifies that the bench analysis detects injected impairments. No hardware has been measured; these numbers are not acquisition performance.

Gates: PROPOSED (M10): engineering targets for E1a bench verification with test signals and phantoms. Not approved requirements; the architect and the safety reviewer may change them. No hardware has been tested.

| case | injected | visible lost (seq) | silent missing (phase) | rate error ppm | drift ppm | transport p95 ms | max skew µs | noise µV rms | gates failed |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| clean | {} | 0 | 0 | 0.0 | 0.1 | 3.7 | 0.8 | 0.67 | none |
| impaired | {"visible_lost": 25, "silent_missing": 9, "skew_us_chip2": 180, "noise_uv": 8.0, "clock_ppm": 60.0, "transport_delay_ms": [20, 90]} | 25 | 9 | 0.0 | 114.1 | 64.9 | 182.7 | 5.33 | BG1a-visible-loss, BG1b-silent-loss, BG3-transport, BG7-skew, BG4-noise |

Note: the drift estimate of the impaired case also absorbs the silent drop (a 9-sample step on the device time axis). Silent drops are therefore checked first (BG1b); drift is only interpreted on drop-free runs.

