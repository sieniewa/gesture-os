# Candidate research-rig designs (M9) — proposed, not purchased

Cost details: `docs/m9/bom.md` (generated from `research/m9/bom.json`). The designs differ above all in **off-the-shelf
vs custom circuit**, which drives safety evidence, time to first recording, and how close the form factor is to a band.

## Requirement coverage
| requirement (`hardware-requirements.md`) | A: research-grade wireless system | B: open ADS1299 board, battery-only | C: custom 16-ch dry band |
|---|---|---|---|
| H1 two rings × 8, 16 monopolar | ✗ individual bipolar sensors; a ring is emulated with 8–16 sensors on a sleeve; no shared monopolar reference | ✓ 16 inputs + REF + BIAS (ADS1299 SRB routing) | ✓ by design |
| H4 ≥ 1 kHz, target 2 kHz | ✓ (research systems at ~2 kHz) | ⚠ only with a high-rate link: the standard dongle gives 125 Hz at 16 ch; the WiFi-class link (≈ 1 kHz on most networks per reseller) is unverified for availability | ✓ (ADS1299 250–16,000 SPS) |
| H5 resolution / noise | ✓ (16-bit EMG per listing) | ✓ (24-bit ΣΔ, 1 µVpp datasheet figure) | ✓ |
| H6/H7 dry-electrode tolerance | ✓ vendor sensors | ⚠ standard passive leads; dry performance unknown | ✓ designed for dry (buffered/high-Z) |
| H9 gel vs dry comparison | ⚠ vendor contacts only | ✓ snap electrodes: gel and dry on the same board | ✓ dry (gel adapter possible) |
| H10–H12 IMU on the same clock | ✓ per-sensor IMU (~148 Hz per listing; verify) | ✗ separate IMU node → hardware sync line required | ✓ same MCU clock |
| H14 transport | vendor base station / SDK | WiFi-class link (bench) | BLE 2M PHY (~1.3 Mbit/s practical) |
| H19–H24 safety evidence | ✓ vendor documentation (review, don't re-test) | ⚠ not a certified device: battery-only use + leakage measurement + review | ✗ until designed, built, tested and reviewed |
| Band form factor | ✗ | ⚠ elastic band with snap carriers | ✓ |
| Cost band (known items, USD) | ≈ 14–41 k (mostly estimate; quotes needed) | ≈ 2.5–6.4 k + unpriced high-rate link | ≈ 0.9–6.2 k parts/fab + engineering + safety testing |
| Time to first safe recording (estimate) | weeks (procurement) | weeks (procurement + leakage check + band fixture) | months (design, layout, fab, firmware, testing, review) |

## Design A — research-grade wireless EMG system (off-the-shelf)
- **What:** 8–16 wireless sEMG sensors with built-in IMU, arranged as two rings on an elastic wrist sleeve, streamed via the
  vendor base station and SDK or LSL into `gesture_os.rt` through a `DeviceAdapter`.
- **Strengths:** documented device safety; high fidelity; per-sensor IMU; fastest route to trustworthy E1a signal-quality
  baselines; a reference against which B or C are later judged.
- **Weaknesses:**
  - highest cost (sensor prices are quote-only);
  - individual bipolar sensors, so no common monopolar reference: the monopolar/CAR montage favoured by the audit cannot be reproduced;
  - not a band; sensor size limits ring density at the wrist.
- **Risks:** budget; vendor lock-in; wrist circumference may not fit 8 sensors per ring.
- **Supplier alternatives (examples, not selections):** Delsys Trigno class; Shimmer3 ExG class (2 ch per unit, configurable
  up to 8 kSPS per spec sheet); OT Bioelettronica wireless probes (specifications not verified in M9).

## Design B — open ADS1299-based board, battery-only, snap electrodes on an elastic band
- **What:** a 16-channel ADS1299 board stack (OpenBCI Cyton + Daisy class) with monopolar inputs (two rings of 8) against
  SRB/REF plus BIAS. An elastic band carries snap studs at 20 mm ring spacing: single-use gel Ag/AgCl first, dry snaps second.
  A separate IMU node (BLE SoC dev kit + 6-axis IMU) has a recorded hardware sync pulse.
- **Strengths:** low cost; open firmware; exactly the audit's preferred montage; gel and dry conditions on the same electronics.
- **Weaknesses:**
  - the **sampling-rate link is the critical unknown**: the standard radio dongle streams 16 ch at only 125 Hz, so ≥ 1 kHz
    needs the WiFi-class shield (availability and price unverified) or SD-card logging (offline only, no E1b real time);
  - two clocks (EMG board, IMU node);
  - not a certified medical device.
- **Safety:** battery-only while worn; the radio link provides isolation from the PC; leakage current measured before the first
  body contact; bias current limiting verified (`safety-power.md`).
- **Alternatives:**
  - an ADS1299 board with USB streaming (HackEEG class): needs the laptop on battery plus a USB isolator; specs unverified;
  - the 8-ch Cyton alone: half the channels.

## Design C — custom 16-channel dry-electrode wrist board
- **What:** 2× ADS1299 (16 ch, 1–2 kSPS); a BLE SoC (nRF52840 class) with the IMU (ICM-42688-P class) on the same timer;
  a protected Li-ion cell with a charge-while-worn interlock; USB only through an ADuM4160-class isolator for the bench;
  16 dry electrodes + REF + BIAS on a flex/elastic band. Firmware streams sequence-numbered blocks with device timestamps.
- **Strengths:**
  - meets every requirement by design;
  - the band form factor is closest to the eventual wristband;
  - one clock for EMG and IMU.
- **Weaknesses:**
  - longest path;
  - the full safety burden (design review, leakage and insulation testing, thermal checks) falls on the project;
  - the 3DC open armband and OpenBCI reference designs reduce but do not remove the work.
- **Rule:** **no body contact until the design has passed an electrical-safety review and leakage testing** (directive §5:
  no improvised unisolated electronics on the body).

## Recommendation (for approval)
1. **E1a/E1b: Design B**, conditional on verifying that a ≥ 1 kHz, 16-channel streaming path exists and can be bought.
   - If it cannot: use B in SD-logging mode for E1a only, and decide between A (budget) and C (time) for E1b.
   - B is the lowest-cost route to the audit's preferred monopolar two-ring montage with gel-vs-dry control.
2. **Design A as a reference** if a partner lab can lend or rent it (one session of A vs B on the same participant would
   calibrate B's signal quality). Buying A outright is justified only if B's link fails and C is too slow.
3. **Design C after E1a**, informed by measured dry-electrode impedance and signal quality, for E1c-scale wear (10+
   participants × 3 days) and as the step toward a band form factor.
