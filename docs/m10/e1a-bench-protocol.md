# M10 E1a test-signal and bench protocol (no human contact)

Scope: verify a candidate acquisition chain (first: B1 = PiEEG-16 + Raspberry Pi, native capture) with **test signals and
electrical phantoms only**, before the independent safety review and before any body contact. Analysis code:
`gesture_os/rt/bench.py`, `tools/m10_bench_analysis.py`. Proposed gates: `research/m10/bench_gates.json` (PROPOSED).
Recordings: `emg-session@2` with `contact="phantom"` (or `"none"`), stored outside the repository.

## Configuration under test (record every run)

`device_config_id`, hardware revision, firmware/software versions (e.g. PiEEG-server 0.52.1, pieeg-core 0.5.1), channel count
(**12 and 16, stated explicitly**), rate (**2,000 S/s/ch target and 1,000 S/s/ch minimum, never reduced to pass**), gain,
reference/bias wiring, power source (battery), host and link (local recording vs live WiFi stream), ambient temperature.

## Test signals and phantoms

| item | specification (proposed) | purpose |
|---|---|---|
| test-signal source | battery-powered; sine 5–500 Hz, chirp, square; amplitude set so that the input is 0.1–5 mV after the attenuator | gain, response, continuity |
| attenuator | 1000:1 resistive divider in a shielded box, low output impedance | mV-level signals from a V-level source |
| continuity sine | 7.3 Hz (non-harmonic of mains and of block sizes) on ≥ 1 channel per ADC chip | silent-drop detection by phase continuity (unambiguous up to fs/(2·f0) ≈ 137 samples at 2 kHz) |
| electrode–skin RC models | per input: 10 kΩ ‖ 47 nF ("gel-like") and 200 kΩ ‖ 4.7 nF ("dry-like"); one model with ±20 % imbalance | noise and CMRR with realistic source impedance |
| saline/agar tank | conductive phantom with the band and electrodes in place | lead-off, motion of leads, bias behaviour |
| loopback pulse | host-commanded GPIO pulse (on the acquisition host's battery supply) into a phantom channel through the attenuator | acquisition-to-host latency (BG10) |

**Instrument rule:** mains-powered instruments only in phantom sessions with no person present; removed before any wear
(`pre-wear-verification.md`).

## Tests

| id | test | procedure | duration | analysis | gate(s) |
|---|---|---|---|---|---|
| T1 | noise floor | all inputs shorted to REF (then RC models); record | 5 min each | `band_rms` 20–450 Hz per channel | BG4 |
| T2 | gain and inter-channel skew | same 100 Hz and 7.3 Hz sine on all channels (both chips) | 2 min | `sine_response` | BG5, BG7 |
| T3 | continuity, rate, drift, transport | 7.3 Hz sine on one channel per chip, all channels recording, at 2 kHz × N ch; local recording and live stream separately | ≥ 30 min (×2: 1 kHz and 2 kHz) | `sequence_audit`, `phase_continuity`, `effective_rate`, `clock_audit` | BG1a, BG1b, BG2, BG3 |
| T4 | frequency response | stepped sine 10, 20, 50, 100, 200, 300, 450, 600 Hz | 10 s per step | `stepped_sine` relative to 100 Hz | BG6 |
| T5 | crosstalk | drive one channel (others shorted to REF), rotate through channels | 10 s per channel | `crosstalk_db` | BG8 |
| T6 | common-mode rejection | mains-frequency sine applied to all inputs + REF vs bias, balanced then ±20 % imbalance | 1 min each | `cmrr_db` | BG9 (balanced) |
| T7 | lead-off | disconnect electrodes, REF and BIAS one at a time on the RC/saline phantom; log disconnect times | 20 events | `lead_off_detection` | BG11 |
| T8 | loopback latency | 200 GPIO pulses at random intervals; local decoding and live path | 5 min | `edge_times` + `loopback_latency` | BG10 |
| T9 | fault behaviour | faults of `pre-wear-verification.md` V5 on the phantom | – | logs, safe state | reviewer |
| T10 | thermal | worst-case run, thermocouple on body-side parts | ≥ 2 h | temperature log | BG12 (reviewer) |
| T11 | IMU synchronisation | tap/drop test: mechanical impulse seen by the IMU and an accelerometer-coupled phantom channel or LED/photodiode seen by camera | 20 events | event alignment residuals (p95) | report (≤ 1 ms target after `ClockSync`) |

Pass/fail is reported per configuration. A configuration that fails continuity (BG1a/BG1b) at 2 kHz is reported as failing the
target; it is also run at 1 kHz, and is acceptable only if it passes there (minimum), stated explicitly. If B1 fails the minimum,
the recommendation is HackEEG (B2) or a borrowed research-grade system (A), per the directive.

## Software self-test (done, R0)

`python tools/m10_bench_analysis.py --synthetic` analyses a clean and an impaired synthetic session. All injected impairments
(25 visible lost samples, 9 silent drops, 180 µs chip skew, 8 µV noise, 20–90 ms transport delay) are flagged and the clean
session passes (`docs/reports/m10-bench-synthetic.md`). This validates the analysis code only.
