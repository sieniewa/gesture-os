# M11 phantom-bench protocol for B1 (PiEEG-16 + Raspberry Pi), v2 of the M10 E1a protocol

**Status: READY. Hardware tests are BLOCKED because no purchase or loan is authorized; no result exists for any configuration.
B1 stays CANDIDATE until the exact purchased or loaned configuration passes.** No person is ever connected. Gates are
PROPOSED. Machine-readable matrix: `research/m11/bench_matrix.json`. Software self-test (R0): `docs/reports/m11-bench-selftest.md`.

## Configuration under test (record every run)

- `device_config_id`: from `research/m11/b1min_package.json`, recomputed after delivery from revision, serials and OS.
- Board revision: photo of the silkscreen.
- Pi model.
- OS / kernel.
- pieeg-core version and wheel hash.
- SPI speed.
- RT status (SCHED_FIFO verified by the capture tool).
- Load.
- Phantom id and wiring.
- Power bank model.

The capture tool writes all of this into `capture.json`.

**Four configurations** (directive §2):
- 12 ch × 1 kHz, 12 ch × 2 kHz, 16 ch × 1 kHz, 16 ch × 2 kHz.
- PiEEG has no 12-channel mode, so 12-channel rows acquire 16 channels and keep IN1–IN6 + IN9–IN14 (layout
  `pieeg12-phantom-v1`, 6 per chip).
- A failure at 2 kHz is reported; it is never hidden by quoting a lower rate.
- The 1 kHz rows are the stated minimum, tested in their own right.

## Workflow

1. On the Pi (battery-powered, phantom only; root or CAP_SYS_NICE):
   - run `gpiodetect`;
   - then capture:
     `python3 bench/pieeg_capture/pieeg_capture.py --channels 16 --rate 2000 --layout pieeg16-phantom-v1 --contact phantom --gpiochip <chip> --config-id <id> --test T3 --seconds 1800 --out <dir>`
   - The tool refuses:
     - other rates (pieeg-core would silently use 250, C3);
     - 12 as a channel count;
     - `contact=body`;
     - runs whose read thread is not SCHED_FIFO.
2. Copy the capture directory off the Pi, then import it:
   `python tools/m11_bench_run.py import --capture <dir> --out <session dir>`
   - Creates an `emg-session@2` with raw codes, per-sample sequence numbers and host receive times.
   - Records the decode-inversion report (ambiguous codes, candidate scales).
3. Analyse: `python tools/m11_bench_run.py analyze --session <dir> [--ladder] [--amp-in-uv A]` gives the gates.
4. Checklist per configuration: `python tools/m11_bench_run.py plan --config 16x2000`.

Recordings stay outside the repository; the recorder refuses repository paths.

## Phantoms (passive; bench only)

| phantom | construction | used in |
|---|---|---|
| amplitude-coded ladder | one sine source → 1000:1 attenuator → resistor ladder; input k receives (k+1)/16; REF to the ladder common | T3, T12 |
| short | every input jumpered to REF (the native path has no input-short register setting, C11) | T1 |
| RC electrode models | per-input electrode–skin RC network (M10 values) | T1, T6, T7 |
| calibrated attenuator | 0.1 % resistors; source amplitude measured with the scope or a calibrated meter | T14 |
| GPIO loopback | Pi GPIO pulse → series resistor → attenuator → one input | T8 |

## Tests

| id | what | signal | duration | analysis | gates |
|---|---|---|---|---|---|
| T1 | noise floor, signal quality (gain 1 fixed, C10) | shorted inputs, then RC models | 5 min each | `band_rms` | BG4 |
| T2 | gain uniformity, inter-chip skew | 100 Hz and 7.3 Hz on all inputs | 2 min | `sine_response` | BG5, BG7 |
| T3 | **sustained acquisition**: visible loss, silent drops, duplicate frames, chip slips, ring/queue buffering, rate, clock drift | 7.3 Hz via the ladder | ≥ 30 min per configuration | `sequence_audit`, `phase_continuity`, `duplicate_frames` (per chip), `interchip_slip`, `clock_audit` (last-sample pairing), capture counters | BG1a, BG1b, BG2, BG7b, BG13, BG14, BG16, BG17 |
| T4 | frequency response | stepped sine 10–600 Hz | 10 s/step | `stepped_sine` | BG6 |
| T5 | crosstalk | one input driven, others shorted | 10 s/input | `crosstalk_db` | BG8 |
| T6 | CMRR, BIAS connected vs open (C19) | mains-frequency common mode | 1 min each | `cmrr_db` | BG9 |
| T7 | lead-off | disconnects on the RC phantom | 20 events | `lead_off_detection` | BG11: **NOT TESTABLE on the stock native path** (lead-off disabled, C11) |
| T8 | transport/loopback latency | 200 GPIO pulses | 5 min | `edge_times`, `loopback_latency` | BG10 |
| T9 | fault behaviour (phantom) | V5 faults | – | logs | reviewer |
| T10 | thermal (board/Pi) | worst case | ≥ 2 h | log | BG12 (reviewer) |
| T11 | IMU synchronisation | tap/drop | 20 events | alignment | report |
| T12 | **channel ordering** and 12-ch channel map | ladder | 1 min | `channel_order_check` | BG15 |
| T13 | **integrity under processing load** | T3 with the real-time decoder + `--cpu-load N`, vs unloaded | 10 + 10 min | T3 analyses | BG19 |
| T14 | **absolute scale and decode** (C12, C13) | calibrated sine; near-zero noisy input | 2 min | `absolute_scale`, `decode_signature` | BG18 |

## New PROPOSED gates (M11)

| gate | metric | limit |
|---|---|---|
| BG7b | inter-chip offset stability over the run (smoothed 1–99 % span) | ≤ 20 µs |
| BG13 | duplicate frames (per chip) | 0 |
| BG14 | inter-chip slips | 0 |
| BG15 | channel order | correct |
| BG16 | bad frames (chip 1 and chip 2) | 0 |
| BG17 | read thread SCHED_FIFO | yes |
| BG18 | implied µV/count vs the scale used | ≤ 2 % |
| BG19 | BG1a/1b/13/14/16 pass under load | yes |

**Expected BG7 outcome (to decide before testing).**
- pieeg-core reads chip 2 only after chip 1, on chip 2's next DRDY edge (C5).
- With synchronous chips this pairs chip-1 sample n with chip-2 sample n + 1: a constant one-sample skew. The raw BG7
  (≤ 50 µs) will then fail although the skew is stable and correctable.
- Question for the architect: does BG7 apply to raw data, or to data compensated for a constant, slip-free skew (BG7b + BG14)?

## Pass, fail and stop rules

| outcome | rule |
|---|---|
| configuration passes | every gate of T1–T6, T8, T12–T14 passes at that configuration. B1 → VERIFIED for that exact configuration only. T7 is reported as not testable; T9–T11 go to the reviewer |
| stop | 12 ch × 1 kHz fails BG1a/BG1b/BG13/BG14 with SCHED_FIFO verified: stop B1; evaluate a revised configuration (SPI 2 MHz, Pi 5, modified reader with kernel edge timestamps) or a borrowed research-grade device |
| a 2 kHz row fails but 1 kHz passes | report both; never relabel 1 kHz as the target |

## Software self-test (done, R0: simulator, not hardware)

`python tools/m11_bench_run.py selftest`:
- runs simulated captures through the real capture tool (separate process), the importer and the analysis;
- detects every injected impairment:
  - visible ring overflow;
  - silent kernel-queue loss;
  - chip-1 duplicates from late reads;
  - chip-2 slips from a 40 ppm clock mismatch;
  - corrupted frames;
  - a missing RT priority;
  - a factor-2 scale error;
  - the decode offset;
  - an uncounted queue drop in a stock CSV.

See `docs/reports/m11-bench-selftest.md`.
