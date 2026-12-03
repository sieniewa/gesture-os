# Risks, alternatives and the decision needed before procurement (M9)

## Risks
| # | risk | likelihood / impact | evidence | mitigation |
|---|---|---|---|---|
| R1 | Dry electrodes give much worse signals than the wet electrodes behind all available benchmarks | high / high | audit finding 5; dry-electrode literature (higher, unstable impedance) | E1a gel-vs-dry comparison on the same electronics (Design B); dry-tolerant AFE (H6/H7) |
| R2 | Re-donning shift defeats a bipolar band; recalibration needs more than 60 s | high / high | audit: bipolar cross-day ≈ 53–56 %, + 1 trial ≈ 72–78 %, 3 trials (≈ 2 min) ≈ 90 %; negative transfer from old data | record 16 monopolar channels in two rings; adaptive/shift-robust decoders; alignment marks; report P2/P3 honestly, never relax gates silently |
| R3 | Accidental external actions far above 1 per 8 h | high / high | replay: hundreds of wrong-label commands per hour | activation + clutch + confirmation + refractory + rejection; vocabulary designed against background activity; ≥ 29.5 h monitored wear before claims |
| R4 | Design B cannot stream 16 ch at ≥ 1 kHz (link availability) | medium / high | standard dongle 125 Hz at 16 ch; WiFi-class link unverified | verify before purchase; fall back to SD logging for E1a only, then A or C |
| R5 | Unsafe improvised electronics | low (with rules) / severe | — | battery-only, isolated data path, leakage test, named reviewer sign-off; Design C only after review |
| R6 | Cross-device sync errors (Design B) | medium / medium | two clocks | hardware pulse on both devices; ≥ 5 min clock fit; reject sessions with sync residuals > 1 ms |
| R7 | Static holds not separable from rest | medium / medium | sEMG partial observability (M8) | vocabulary based on onsets/dynamics; IMU context; measured in E1a |
| R8 | Licence contamination of product models | low / high | non-commercial Meta datasets | separate manifests + checkpoint provenance checker (`gesture_os/data_provenance.py`) |
| R9 | Budget overrun (Design A) | medium / medium | quote-only sensor prices | buy A only if B's link fails and C is too slow; seek loan/rental |

## Alternatives if sEMG E1 fails
- **Active acoustic band** (approved fallback): commodity speakers/microphones with a ≥ 48 kHz audio front-end, FMCW 18–24 kHz
  (EchoWrist-class), a calibrated reference rather than MediaPipe-only labels; same protocols, recorder and gates.
  Specific failure triggers:
  - E1a dry signal quality unusable for most donnings;
  - E1b P2 below 85 % after the best recalibration within 60 s;
  - A2 unattainable because static holds cannot be separated from rest.
- **sEMG + IMU with a reduced vocabulary** emphasising dynamic gestures.
- **Ring augmentation** remains conditional. It needs the wrist-only baseline first, then a ring-vs-no-ring comparison against
  the same references: observability, thumb vs index placement, tracking, gesture reliability, calibration burden, power,
  comfort and false activations. An IMU ring does not measure finger joint angles directly.

## Decision needed before procurement
1. **Approve Design B** (open ADS1299 board, battery-only, two-ring monopolar band, gel then dry) for E1a/E1b, **conditional on
   confirming a purchasable ≥ 1 kHz, 16-channel streaming path**, with a budget ceiling (proposed: ≈ 6.5 k USD known items +
   the link + safety testing).
2. **Name the electrical-safety reviewer** and approve the safety rules (`safety-power.md`), including the leakage test before
   first wear.
3. **Choose the Design A policy:** borrow/rent for one calibration session (recommended), buy, or skip.
4. **Approve Design C** as a post-E1a work package (design + review only, no build until E1a data exist).
5. **Confirm the A5 statistic** (p95 assumed) and whether A2 is evaluated per participant, pooled, or both (both assumed).
6. **Consent/privacy/ethics path** for E1c (≥ 10 participants × 3 days).
