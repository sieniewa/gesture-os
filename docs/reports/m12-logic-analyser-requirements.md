# M12 logic-analyser requirements for the B1 timing bench (paper + R0 simulation)

> Requirements are PROPOSED engineering rules, not vendor specifications. No analyser has been selected, borrowed or purchased (the directive approves an analyser for the bench plan, not an item). The decode sweep is an idealised simulation (R0): it ignores input thresholds, ringing, crosstalk and USB drops, so it is a lower bound. The bench instrument-acceptance test LA0 decides. Regenerate: `python tools/m12_timing_sequence.py requirements`.

## Signals (Raspberry Pi GPIO, 3.3 V CMOS)

| signal | where | needed for |
|---|---|---|
| DRDY1 | GPIO 26 (header pin 37) | steps 1-4 (conversion instants) |
| DRDY2 | GPIO 13 (header pin 33) | steps 1-4 |
| CS1 | SPI0 CE0, GPIO 8 (pin 24) | step 3 readout, opcode decode |
| CS2 | GPIO 19 (pin 35, software chip select) | step 3 readout, opcode decode |
| SCLK | GPIO 11 (pin 23) | SPI decode (START opcodes, readout bytes) |
| MOSI | GPIO 10 (pin 19) | SPI decode (START opcodes) |
| MISO | GPIO 9 (pin 21) | SPI decode (status words) |
| START | ADS1299 START pin: test point NOT documented; probe only at a documented point | step 2, only at a documented test point |
| GND | Raspberry Pi ground (header pin 39 or another GND pin) | common reference |

## Capture modes

| mode | channels (min) | minimum sample rate | duration | rule |
|---|---|---:|---:|---|
| timing (DRDY1/2, CS1/2, START) | 5 (4) | 1 MS/s (recommended 4) | ≥ 120 s | edge quantization ≤ 1 µs (5 % of the 20 µs tolerance) |
| SPI decode (+ SCLK, MOSI, MISO) | 8 (6) | 16 MS/s at SCLK 4 MHz | ≥ 10 s | ≥ 4 samples per SCLK period |

- relative DRDY frequency is independent of the analyser's crystal error.
- an 8-channel analyser streaming 1 byte per sample at R MS/s needs R MB/s sustained over USB 2.0 (480 Mbit/s signalling): streaming without drops at the chosen rate is verified in LA0, never assumed.
- SPI clock: the native path uses 4 MHz (C16). If 4 MHz cannot be decoded reliably, a 2 MHz run is a DIFFERENT device configuration and is labelled as such.

## Idealised decode sweep (R0)

| samples per SCLK | analyser rate at 4 MHz | SCLK duty | byte errors / bytes | ambiguous bits |
|---:|---:|---:|---:|---:|
| 2 | 8 MS/s | 0.5 | 63 / 1100 | 247 |
| 2.5 | 10 MS/s | 0.5 | 0 / 1100 | 0 |
| 3 | 12 MS/s | 0.5 | 0 / 1100 | 0 |
| 4 | 16 MS/s | 0.5 | 0 / 1100 | 0 |
| 6 | 24 MS/s | 0.5 | 0 / 1100 | 0 |
| 8 | 32 MS/s | 0.5 | 0 / 1100 | 0 |
| 2 | 8 MS/s | 0.4 | 257 / 1100 | 416 |
| 2.5 | 10 MS/s | 0.4 | 140 / 1100 | 326 |
| 3 | 12 MS/s | 0.4 | 0 / 1100 | 1 |
| 4 | 16 MS/s | 0.4 | 0 / 1100 | 0 |
| 6 | 24 MS/s | 0.4 | 0 / 1100 | 0 |
| 8 | 32 MS/s | 0.4 | 0 / 1100 | 0 |

Even with ideal edges, 2–2.5 samples per SCLK period lose bits once the duty cycle departs from 50 %. The 4× rule has margin only in this idealised model.

## Analyser classes (paper only; no item selected)

| class | timing capture | SPI decode, 4 MHz | SPI decode, 2 MHz | note |
|---|---|---|---|---|
| fx2_class_8ch_24MSps | PASS_ON_PAPER | MARGINAL (6× SCLK) | PASS_ON_PAPER (12× SCLK) | low-cost USB analysers (listings 10-45 USD, M11b); sustained streaming rate unverified |
| mid_range_16ch_100MSps | PASS_ON_PAPER | PASS_ON_PAPER (25× SCLK) | PASS_ON_PAPER (50× SCLK) | class only; not priced; a loan candidate |
| lab_mso_4digital_1GSps | PASS_ON_PAPER | FAIL (4 channels < 6) | FAIL (4 channels < 6) | mixed-signal oscilloscope class with 4 digital/analog inputs; timing capture only (4 signals) |

MARGINAL means the class meets the 4× rule with less than 2× margin; on paper a 24 MS/s class decodes 4 MHz SPI at 6× but whether it streams 8 channels continuously without drops on the host is unknown. LA0 checks exactly that.

## LA0 instrument acceptance (before any timing record counts)

1. A known SPI byte pattern at the configuration's SCLK (for example from the Pi's own SPI with MOSI looped to an analyser input, no PiEEG attached) decodes with zero byte errors over ≥ 1,000,000 bytes.
2. A continuous capture of ≥ 120 s at the chosen rate with the analyser software reporting no dropped samples.
3. One GPIO edge fanned to two inputs shows ≤ 1 sample channel-to-channel skew.
4. The sample rate meets the table above.

## Bench conditions

- Phantom bench only; no person connected. The analyser is never connected during body contact.
- The analyser's USB ground joins the Pi ground. Use a laptop on battery and disconnect the analyser for the noise and CMRR tests (T1, T6) so it cannot change those results.
- Do not probe ADS1299 pins directly (fine-pitch, undocumented test points); probe only the Pi header signals above.

