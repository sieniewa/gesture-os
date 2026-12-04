# M11 B1 hardware / firmware / software compatibility (documentation level)

**Status: documented from vendor source code, documentation and the supplier listing on 2026-12-04. Nothing has been measured.
B1 stays CANDIDATE until the exact purchased or loaned configuration passes the phantom bench (`phantom-bench-protocol.md`).**
Machine-readable record: `research/m11/pieeg_native_path.json` (facts, 20 caveats with file/line evidence and the bench test
that checks each).

## Sources inspected

| component | version / commit | licence | how inspected |
|---|---|---|---|
| PiEEG-16 board | docs: "PiEEG-16 V1.1"; listing: no revision (Elecrow SKU CQA240229G16) | – | docs.pieeg.com (pages updated 2026-12-01), Elecrow listing |
| pieeg-core (native acquisition) | 0.5.1, commit 0ff3003 (2026-11-08); PyPI wheels 2026-11-08 | AGPL-3.0-or-later | full read of `src/acquisition.rs`, `adc_config.rs`, `decode.rs`, `spsc.rs`; wheel SBOM |
| pieeg-server | 0.52.1, commit b7db5e2 (2026-11-26) | MIT | `acquisition.py`, `recorder.py`, `__main__.py`, `profiles.py` |
| PiEEG-16 SDK repo | commit c4f0498 (2026-10-29) | no licence in tree | README |

The source was read, not executed.

## Host and software compatibility

| item | documented | caveat |
|---|---|---|
| Raspberry Pi model | Pi 4 or Pi 5 (board README, docs, listing) | Pi 4 4 GB / 8 GB are priced on the supplier page; Pi 5 price not verifiable from here |
| OS | "Raspberry Pi OS" (no release stated) | record release and kernel per session |
| Python | pieeg-core wheels for CPython 3.11, 3.12, 3.13 (manylinux2014 aarch64/armv7l, built with `--features hardware`) | aarch64 cp311 wheel sha256 `df29eea1…68236` |
| GPIO chip | docs: Pi 4 = `/dev/gpiochip0`; Pi 5 = `pinctrl-rp1` (`gpiochip0` on newer OS, `gpiochip4` on older) | pieeg-core and pieeg-server default to `/dev/gpiochip4` (C17): pass it explicitly after `gpiodetect` |
| SPI | SPI0, CE0 for chip 1, GPIO 19 software CS for chip 2, DRDY 1 = GPIO 26, DRDY 2 = GPIO 13 | native path uses 4 MHz on both Pi models (C16) |
| real-time | pieeg-core raises its read thread to SCHED_FIFO 80 | needs root or CAP_SYS_NICE; otherwise only a warning; the vendor's own code comment cites "~16 % jittery loss at 2 kSPS" without it (C9) |
| power | 5 V / 3 A power bank, up to 10,000 mAh; no mains connection | vendor instruction, not proof of safety (C20) |

**Recommended bench host:** Raspberry Pi 4 Model B 4 GB.
- It is priced on the same supplier page and is pieeg-server's default profile.
- Pi 5 is an equal alternative only once its price and stock are confirmed.

## Native acquisition combinations (pieeg-core 0.5.1)

| parameter | supported | note |
|---|---|---|
| channels | 8, 16, 24 | **no 12-channel mode** and no channel power-down (C4) |
| rate (SPS) | 250, 500, 1000, 2000, 4000 | any other value silently becomes 250 (C3) |
| gain | 1 (fixed: CHnSET = 0x00) | changing gain needs a modified pieeg-core (C10) |
| lead-off, test signal, input short | not available on the native path | T1 needs physical shorting; T7/BG11 not testable on the stock path (C11) |
| output | `(seq, wall-clock t, [µV × N])` per DRDY edge of chip 1 | seq counts every edge; ring overflow counted (C18) |

### The four configurations the directive requires

| bench config | acquisition call | channels analysed | SPI load | rate checks |
|---|---|---|---|---|
| 12 ch × 1 kHz | `NativeAcquisition(16, 1000)` | 12 per channel map (`research/m11/bench_matrix.json`) | 16-ch frames | BG2 at 1,000 |
| 12 ch × 2 kHz | `NativeAcquisition(16, 2000)` | 12 | 16-ch frames | BG2 at 2,000 |
| 16 ch × 1 kHz | `NativeAcquisition(16, 1000)` | 16 | 16-ch frames | BG2 at 1,000 |
| 16 ch × 2 kHz | `NativeAcquisition(16, 2000)` | 16 | 16-ch frames | BG2 at 2,000 |

Because PiEEG has no 12-channel mode, the 12-channel configurations differ from the 16-channel ones only downstream:
- what is stored and analysed;
- decoder load in T13.

This is stated in every session record, so a 12-channel result is never presented as a different acquisition mode.

## What the stock vendor path does not provide, and what M11 adds

| gap (caveat) | consequence | M11 response |
|---|---|---|
| stock CSV recorder discards seq (C1) and drops oldest frames uncounted when its queue fills (C2) | visible loss not auditable; silent loss possible | `bench/pieeg_capture/pieeg_capture.py` drains pieeg-core directly into binary files with seq, wall time, host monotonic receive time, `dropped` and `bad_frames` |
| separate chip starts; clock sharing undocumented (C5) | inter-chip offset, possible chip-2 slips with no seq gap | `bench.interchip_slip` tracks cross-chip phase through ≥ 30 min runs |
| no ADC FIFO + queued edges (C6) | duplicate frames with continuous seq | `bench.duplicate_frames` audit on every run |
| wall-clock timestamps (C8) | NTP steps | device time = seq / fs; host monotonic times per batch |
| RT priority silently optional (C9) | large loss at 2 kHz | capture preflight reads the read thread's policy from `/proc` and refuses non-RT runs unless explicitly labelled |
| decode scale without gain term (C12); negative offset 2 counts (C13) | possible factor-2 amplitude error; small zero-crossing error | importer recovers raw counts, keeps both candidate scales, flags ambiguous samples; T14 measures absolute scale |
| only chip-2 status validated (C15) | corrupted chip-1 frames delivered | `bad_frames[0] > 0` fails the integrity check |

## Hardware details still unknown (vendor questions in `research/m11/b1min_package.json`)

- Revision of the unit that would ship.
- Whether the two ADS1299 share a clock and start pin.
- Series current limiting and protection on electrode, SRB1 and BIAS lines.
- Schematic availability for the independent reviewer.
- Intended decode scale.
- Measured native drop rate.
