# M12 inter-chip timing: synchronization prerequisite, the eight steps, and the fallback hierarchy

Status: **PROPOSED** (architect directive M12 §2). No hardware has been measured. B1 (PiEEG-16) stays CANDIDATE.

- Machine-readable spec: `research/m12/timing_sequence.json`.
- Evaluator: `python/gesture_os/rt/sync.py` (`evaluate_sequence`).
- Runner: `python tools/m12_timing_sequence.py run --manifest sequence.json`.
- Simulated self-test (R0): `python tools/m12_timing_sequence.py selftest` → `docs/reports/m12-timing-sequence-selftest.md`.
- Logic-analyser requirements: `python tools/m12_timing_sequence.py requirements` → `docs/reports/m12-logic-analyser-requirements.md`.

The M11b two-level protocol (`docs/m11b/timing-spec.md`, BG7 / BG7b / BG14) is unchanged and runs inside steps 4–8. What
M12 adds is a **prerequisite**: a constant-skew correction is approved only when the physical architecture permits
defensible synchronization. "Sequential SPI readout does not necessarily mean sequential ADC acquisition", and it does not
mean simultaneous acquisition either. Both are measured.

## 1. What the documentation says about PiEEG-16 synchronization

| question | documented answer | source |
|---|---|---|
| Do the two chips share a conversion clock? | **Not stated.** The vendor's native code writes `CONFIG1 = 0x90 \| DR` to both chips with `CLK_EN = 0`, so neither chip drives its oscillator onto a CLK pin. A common clock is possible only if the board has its own oscillator wired to both chips' CLK pins with CLKSEL selecting it. That is undocumented. | PiEEG-core 0ff3003 `src/acquisition.rs` lines 345–398 (`configure_chip`), 577–581 (16-ch path); PiEEG-16 docs specification page ("Both chips get the same settings", CONFIG1 0x96 at 250 SPS), last updated 2026-12-01 |
| What does the vendor do on its 24-channel board? | **Shares a clock explicitly.** Chip 1 gets `CLK_EN = 1` to drive "the shared CLK net for chips 2 and 3". Starts are ordered 3 → 2 → 1 "so when chip 1's DRDY falls, chips 2 and 3 already have their conversion ready". | PiEEG-core 0ff3003 lines 167–169, 351–354, 549–575 |
| How are the PiEEG-16 chips started? | **Separately, by SPI opcode.** Chip 1 is configured and started (RDATAC, START) first. Chip 2 is then woken, stopped, reset, given a 10 ms wait, configured and started by its own START opcode while chip 1 is already converting. | PiEEG-core 0ff3003 lines 357–398, 577–583; docs start-up sequence "WAKEUP, STOP, RESET, SDATAC, write the registers below, then RDATAC and START" |
| Is the START pin used? | **Not stated** (tied, GPIO-driven, or unused). The docs list only the START opcode (0x08). | PiEEG-16 docs specification page |
| Chip arrangement | "Two independent chips on one SPI bus, each with its own chip select and DRDY line (not daisy-chained)". DRDY1 = GPIO 26, DRDY2 = GPIO 13, CS2 = GPIO 19 (software), CS1 = CE0. | PiEEG-16 docs specification page |
| Simultaneous sampling claim | The intro page says each ADS1299 "digitises its 8 channels at the same moment, 250 times per second", with no mechanism given. That describes the channels within one chip; the page makes no inter-chip claim. Treated as unverified for inter-chip timing. | PiEEG-16 docs intro page |
| Schematic | **None published** in the PiEEG-16 repository (58 files at c4f0498: SDK scripts, datasets, case STL, images, a quick-start PDF). | `git ls-files` of github.com/pieeg-club/PiEEG-16 at c4f0498 |
| ADS1299 multi-device synchronization | Search-result summary of the TI datasheet SBAS499C: devices can be synchronized with the START pin, and one device's clock (`CLK_EN = 1`) can serve as the external clock of the others. **The datasheet itself could not be fetched from this environment.** These statements are to be checked by the reviewer or owner against SBAS499C ("Multiple Device Configuration"). | search result, 2026-12-05 |

**Expected regime from the code alone:**

- If the board has no shared oscillator, the chips run on independent clocks: offset drifts and samples slip (fails step 1).
- If it has one, the separate START opcodes give a sub-sample phase that changes after every restart: phase = START gap
  modulo the sample period. That fails step 2, and no constant correction is permitted.
- The only regime that passes is a common clock with a reproducible start, which the documentation does not describe.

**Only the bench decides.** This is a prediction, not a result.

## 2. The eight steps (directive §2, in order)

| step | what | rule (spec) | needs |
|---|---|---|---|
| 1 | Shared or synchronized ADC conversion clocks | Relative DRDY frequency f_B / f_A − 1 from one analyser time base (the analyser's own crystal error cancels). **COMMON_CLOCK** if the upper bound (\|rel\| + 3 SE) projected over a 3,600 s session stays within 20 µs. **SEPARATE_CLOCKS** if the lower bound exceeds it. Otherwise INDETERMINATE (fail). | LA0-verified analyser; DRDY1 + DRDY2 record per calibration restart, ≥ 60 s |
| 2 | How START and DRDY operate on both devices | Circular conversion phase reproducible across ≥ 3 restarts per rate within 20 µs (**DETERMINISTIC**). START opcodes decoded from SPI: with a common clock the phase must equal the START gap modulo T. START pin state reported when probed at a documented point. | DRDY records over ≥ 3 restarts; optional SCLK/MOSI/CS during start-up |
| 3 | Conversion and readout timing, measured independently | DRDY conversion offset and jitter; CS readout latency on both chips; zero overruns, missed or repeated reads | DRDY1/2, CS1/2 |
| 4 | Fixed skew | Per-rate calibration constant (phase method) split into whole and sub-sample parts. Phase constant = paired whole samples + DRDY offset within 20 µs (BG14f). Raw offset determined (BG14a). | T2 calibration runs + DRDY record |
| 5 | Correction stability across rates and restarts | BG14b protocol validity (≥ 3 restarts, disjoint from evaluation, one configuration) and BG14c, judged on the protocol and independent of the step-1/2 block | calibration + evaluation restarts |
| 6 | Documented correction without obscuring raw timing | Correction applied **only if steps 1, 2 and 5 pass**; parameters reported; BG7 raw offset reported for every run. Otherwise **BLOCKED** and no correction is applied. | – |
| 7 | ≤ 50 µs p99 gate | BG7b, on the raw offset when no correction is permitted | evaluation + sustained runs |
| 8 | Sustained recording, dropped samples, drift | BG14d (≥ 1,800 s per rate) + zero sequence gaps or duplicates in every run + step 1 on any logic-analyser record of a sustained run | T3 with sequence numbers |

**Verdicts** (`sync.sync_assessment`):

| verdict | meaning | correction |
|---|---|---|
| SYNCHRONIZED | common clock on every record + reproducible phase at every protocol rate | constant per-rate correction may be calibrated (steps 4–5 still decide) |
| COMMON_CLOCK_PHASE_VARIES | common clock; phase changes per restart | **not permitted**. A per-restart correction measured from DRDY edges would be a new method needing architect approval |
| SEPARATE_CLOCKS | offset drifts | not permitted (fallback hierarchy) |
| INDETERMINATE | records too short, too few restarts, insufficient resolution | not permitted |
| NOT_MEASURED | no LA0-verified record | not permitted |

**Code change in M11b's evaluator:** `skew.evaluate_timing(..., correction_permitted=False)` computes and reports every
calibration (`valid_protocol`) but applies none. BG7b is then evaluated on the raw offset. The default (`True`) is the M11b
behaviour; the stored M11b self-test reproduces byte for byte.

## 3. Simulated self-test (R0)

Results: `docs/reports/m12-timing-sequence-selftest.md`. Analyser records are quantized to a 24 MS/s class; LA0 is a
simulated record.

| scenario | steps 1–8 | verdict |
|---|---|---|
| common clock + shared START line | all PASS | SYNCHRONIZED |
| documented vendor 16-ch start-up, **assuming** a board-level common clock | 1 PASS, 2 FAIL, 6 BLOCKED, 7 FAIL on the raw offset | COMMON_CLOCK_PHASE_VARIES. The decoded START gap predicts the DRDY phase within 0.04 µs on every restart |
| separate oscillators, +20 ppm (illustrative) | 1 FAIL (20.00 ppm recovered) | SEPARATE_CLOCKS |
| no LA0 record | 1–4 NOT_MEASURED, 6 BLOCKED | NOT_MEASURED |
| single chip, 8 channels | 1–7 NOT_APPLICABLE | REDUCED_SCOPE_8CH, never counts towards 12/16 |

None of this says anything about the real board.

## 4. Channel scope (directive: no silent eight-channel claims)

`sync.acquisition_scope` labels every bench report:

| label | configuration | counts towards |
|---|---|---|
| FULL_16CH | two chips, 16 channels used | H3 minimum 12 and target 16 (if every gate passes) |
| FULL_12CH | two chips (16-channel acquisition, C4), 12 used | H3 minimum 12 only |
| REDUCED_SCOPE_8CH | one chip, ≤ 8 channels | **nothing**: a separately labelled reduced-scope experiment; inter-chip timing not applicable and not demonstrated |
| OTHER | anything else | nothing |

## 5. Fallback hierarchy (directive §2)

| rank | option | status | condition |
|---|---|---|---|
| 1 | Verify, and only if steps 1–5 pass correct, B1 synchronization on the stock board | **PREFERRED** | steps 1–8 pass at 12/16 ch and 1/2 kHz |
| 2 | Hardware clock / START synchronization | **INVESTIGATE** (documented capabilities only) | the supplier documents a shared CLK net, or CLKSEL/CLK access plus a common START line (schematic or written answer). Any change is reviewed by the electrical-safety reviewer and is a new device configuration. **No board modification is authorized.** Enabling `CLK_EN` on chip 1 in software (as on PiEEG-24) does nothing unless chip 2's CLK pin is connected and its CLKSEL selects the external clock |
| 3 | Single chip, ≤ 8 channels | **reduced-scope experiment only** | labelled REDUCED_SCOPE_8CH; never counts towards 12/16 |
| 4 | Borrow qualified research equipment | **preferred alternative if B1 fails** | loan agreement; the manufacturer documents its synchronization; same gates |
| 5 | HackEEG × 2 | **not approved** without its own synchronization proof | documented inter-board clock/START sync + steps 1–8 |

Supplier questions added to the quote request (`docs/m12/procurement-status.md`):

- Do the two ADS1299 on the supplied PiEEG-16 revision share one clock? Which pin or oscillator, and what is the CLKSEL
  state?
- Is the START pin of each chip tied, connected to a GPIO, or common?
- Is a schematic available?

## 6. Instrument (directive §1: "confirm the logic analyzer can reliably resolve DRDY, START, CS and SPI")

Paper requirements and an idealised decode simulation: `docs/reports/m12-logic-analyser-requirements.md`.

- Timing capture (DRDY1/2, CS1/2, START): ≥ 1 MS/s (edge quantization ≤ 1 µs = 5 % of the 20 µs tolerance), recommended
  4 MS/s, ≥ 120 s, 4–5 channels.
- SPI decode (+ SCLK, MOSI, MISO): ≥ 4 samples per SCLK period, so ≥ 16 MS/s at the native 4 MHz, 6–8 channels.
  - In the idealised simulation, decoding fails at 2–2.5× with a 40 % duty cycle and is error-free from 3×.
  - Real thresholds, ringing and USB streaming are not modelled.
- A 24 MS/s 8-channel class is PASS-on-paper for timing and **MARGINAL** for 4 MHz SPI decode (6×). Whether it streams
  continuously without drops is unknown.
- **Instrument acceptance LA0** must pass before any record counts:
  1. a known SPI pattern decodes with zero byte errors over ≥ 10⁶ bytes;
  2. a ≥ 120 s continuous capture with no dropped samples;
  3. ≤ 1 sample channel-to-channel skew;
  4. the sample rate meets the table.
- START is probed only at a documented test point. ADS1299 pins are not probed directly.
- Bench conditions: phantom only. The analyser is never connected during body contact. Use a laptop on battery, and
  disconnect the analyser for T1/T6.
- The directive approves an analyser for the bench plan, **not an item**. No analyser is selected, borrowed or purchased.
