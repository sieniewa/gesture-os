# B1-min phantom bench: owner approval request (final draft, not sent)

**Nothing has been purchased, quoted or ordered, and no supplier has been contacted.** This asks the project owner to
approve a **not-to-exceed amount of 1,600 USD** for a bench-only kit. Payment happens only after the conditions in §3.
Prices are public listings re-checked on 2026-12-05, or estimates. They are not quotations.

Data: `research/m11b/b1min_purchase_request_final.json` (totals computed and tested). It supersedes the B1-bench section of
`research/m11/b1min_package.json`, which stays unchanged as the M11 record.

## 1. What it is for, and what it is not

- **For:** E1a phantom and bench verification of the PiEEG-16 native acquisition path: bench tests T1–T14, the inter-chip
  timing gates BG7/BG7b/BG14 (`docs/m11b/timing-spec.md`) and the loopback latency.
- **Not for:** electrodes on skin, body contact, or any participant. No human contact with PiEEG-16 unless all three hold:
  - a qualified independent reviewer has assessed the exact configuration;
  - the required electrical verification is complete;
  - the owner separately approves.
- **Procurement readiness is not acquisition verification.** The board's timing, noise and drop rate stay unverified until
  the bench tests run.
- **B1 remains CANDIDATE.** This request selects no product component.

## 2. Items (USD)

| item | qty | low | high | basis |
|---|---:|---:|---:|---|
| PiEEG-16 shield | 1 | 450 | 450 | Elecrow listing 2026-12-05: "$450.00", "In stock", sold by PiEEG (UK). No revision shown. pieeg.com not reachable from here; a 390 USD search snippet is unverified and unused |
| Raspberry Pi 4 Model B 4 GB (8 GB: 135) | 1 | 85 | 135 | Elecrow add-on (M11); 2026-12-05 retail 120 (SparkFun, Adafruit) |
| microSD 32 GB A2 | 1 | 10 | 20 | estimate |
| HAT-compatible cooling | 1 | 10 | 30 | estimate |
| 5 V / 3 A power banks (one charges away from the rig) | 2 | 50 | 120 | estimate |
| short, thick USB cable | 1 | 5 | 15 | estimate |
| battery-powered test-signal source; must produce the T2 two-tone signal (7.3 + 100 Hz) | 1 | 30 | 250 | estimate |
| passive phantoms (1000:1 attenuator, divider ladder, shorting jumpers, RC models, metal enclosure) | 1 | 50 | 160 | estimate |
| leads, headers, perfboard, GPIO loopback lead | 1 | 10 | 25 | estimate |
| **new:** USB logic analyser, 8 ch, 24 MS/s, sigrok-compatible, for BG14f (DRDY1/2, CS1/2) | 1 | 10 | 45 | SparkFun TOL-18627 listing 26.95; clones 9–44 |
| **required total** | | **710** | **1,250** | |
| contingency 25 % (shipping, VAT/duties, price drift to the quote) | | | +313 | |
| **not-to-exceed (rounded up to 100)** | | | **1,600** | |
| optional, borrow if possible: multimeter 0–40, scope 0–600, IMU breakout 15–40 | | | +680 | not in the NTE |

The owner may strike the logic analyser. Without it, BG14f fails as "not measured" and the bench timing gate cannot pass.

## 3. Sequence: loan first, then quotes, then payment

1. **University equipment loan request** (owner; template in `docs/m11/borrowing-feasibility.md`). If a research-grade
   amplifier can be borrowed for the bench stage, defer this purchase. The PiEEG-specific checks (caveats C1–C12) still need
   the PiEEG itself.
2. **Written quotations** (owner) from Elecrow and/or PiEEG, with the supplier questions in §4.
3. **Pay only if** the quoted total is ≤ 1,600 USD and these checklist items are closed:
   - PP1: written quotation;
   - PP2: revision confirmed in writing;
   - PP6: loan answer received.

   Otherwise return to the architect.

| # | item | status |
|---|---|---|
| PP1 | availability and itemized price | PARTIAL: listing re-checked; no written quote |
| PP2 | exact revision supplied | OPEN: neither the listing nor the docs intro page (updated 2026-12-01) shows a revision |
| PP3 | Pi compatibility | DOCUMENTED: Pi 4 and Pi 5 named as hosts |
| PP4 | native path, channel/rate combinations | DOCUMENTED with caveats (no 12-ch mode; stock recorder loses sequence numbers) |
| PP5 | complete bench kit | DONE, including the logic analyser |
| PP6 | university loan checked | OPEN (owner) |
| PP7 | qualified safety reviewer | OPEN; not needed for this bench purchase, required before any body contact |

## 4. Supplier questions (send with the quotation request)

1. Which board revision ships today, how is it marked on the PCB, and has anything changed since the published V1.1
   documentation?
2. Do the two ADS1299 share one clock, and is START shared? Are DRDY and CS of both chips reachable on test points or headers
   for a logic analyser?
3. Is there series current limiting and protection on the electrode, SRB1 and BIAS lines? Can an independent reviewer see
   the schematic?
4. What is the measured drop rate of NativeAcquisition at 16 ch × 2 kSPS on Pi 4 and Pi 5?
5. Is the decode scale 4.5 V / (2^24 − 1) per count intended at gain 1?
6. What are the commercial licence terms for pieeg-core (information only)?
7. Please include in the written quotation: shipping to the owner's country, taxes, delivery time, warranty and returns.
