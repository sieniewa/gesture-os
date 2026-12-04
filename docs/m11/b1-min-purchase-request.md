# B1-min purchase request (DRAFT for the project owner, not sent)

**No money may be spent without separate owner approval. Nothing has been purchased, quoted or ordered, and no supplier has
been contacted.** Prices are supplier listings fetched on 2026-12-04 or engineering estimates, not quotations.
Data: `research/m11/b1min_package.json` (totals computed there; tested).

## What is requested: the bench-only configuration "B1-bench"

**Purpose:** E1a phantom and bench verification of the PiEEG-16 native 1–2 kHz acquisition path (tests T1–T14).

**Explicitly excluded:**
- electrodes on skin;
- body contact;
- any participant.

Draft device configuration id: `b1-bench-draft-b69699d087`. It is recomputed after delivery from:
- the actual board revision;
- the Pi model and serial;
- the OS release.

| item | qty | price (USD) | type |
|---|---:|---:|---|
| PiEEG-16 shield (V1.1 per docs; revision to be confirmed) | 1 | 450 | listing, "In stock", sold by PiEEG (UK) via Elecrow |
| Raspberry Pi 4 Model B 4 GB (8 GB: 135) | 1 | 85–135 | listing (supplier add-on) |
| microSD 32 GB A2 | 1 | 10–20 | estimate |
| HAT-compatible cooling | 1 | 10–30 | estimate |
| 5 V / 3 A power banks (one charges away from the rig) | 2 | 50–120 | estimate |
| short, thick USB cable | 1 | 5–15 | estimate |
| battery-powered test-signal source | 1 | 30–250 | estimate |
| passive phantoms: 1000:1 attenuator, amplitude-coded divider ladder, shorting jumpers, RC electrode models, metal enclosure | 1 | 50–160 | estimate |
| leads, headers, perfboard, GPIO loopback lead | 1 | 10–25 | estimate |
| **required total** | | **700–1,205** | |
| optional: multimeter 0–40, scope 0–600 (borrow), IMU breakout 15–40 | | +15–680 | estimate |

Excluded from all totals:
- taxes, duties and shipping;
- the independent safety review;
- engineering time.

The M10 estimate was 695–1,195. The new range differs only by the itemized phantom/wiring split.

## What is NOT requested: the later wear configuration "B1-wear"

These items are listed only so the bench purchase is not mistaken for a wearable system. They are bought only after:
1. B1-bench passes the bench gates;
2. pre-wear verification V0–V9 is complete;
3. an independent qualified reviewer signs for the exact configuration;
4. the owner separately authorises body contact.

| item | price |
|---|---|
| independent electrical-safety review incl. leakage measurement | quote (M9 estimate 200–3,000) |
| electrodes (gel and dry), skin preparation | quote, after reviewer requirements |
| leads and connectors acceptable to the reviewer (shrouded, strain relief, break-away) | quote |
| PiEEG EMG/ECG kit (contents unconfirmed) | 85 (listing) |
| two-ring band / electrode carrier, insulating enclosure | quote |
| thermocouple logger (T10) | 15–40 |
| reviewer-required modifications (e.g. current limiting, bias configuration) | unknown |

## Pre-payment checklist (directive §1)

| # | requirement | status | what closes it |
|---|---|---|---|
| PP1 | current availability and itemized price | PARTIAL: listing only | owner requests a written quotation incl. shipping, taxes, delivery, warranty |
| PP2 | exact hardware revision supplied | OPEN | supplier confirms in writing (docs say V1.1); photo of the silkscreen on delivery |
| PP3 | Pi compatibility and supported software versions | DOCUMENTED (`compatibility.md`) | bench confirmation |
| PP4 | native path and channel/rate combinations | DOCUMENTED with caveats: no 12-ch mode; the stock recorder loses sequence numbers | bench T3 |
| PP5 | all components for a functioning phantom bench | DONE (table above) | – |
| PP6 | university borrowing checked | OPEN (`borrowing-feasibility.md`) | owner sends the lab request |
| PP7 | qualified safety reviewer identified, requirements obtained | OPEN (`safety-review-pathway.md`) | owner contacts candidate reviewers |

**Recommendation.**
- Ask the owner for approval in principle now.
- Pay only after PP1, PP2 and PP6 are closed, i.e. after a written quote, a confirmed revision and a borrowing answer.
- If a lab can lend a research-grade system for the bench stage first, prefer the loan and defer the purchase.

## Questions for the supplier (send with the quotation request)

1. Which board revision ships today (V1.1?), and how is it marked?
2. Do the two ADS1299 share one clock and start synchronously?
3. Series current limiting and protection on electrode, SRB1 and BIAS lines? Can an independent reviewer see the schematic?
4. Measured drop rate of `NativeAcquisition` at 16 ch × 2 kSPS on Pi 4 and Pi 5?
5. Is the decode scale 4.5 V / (2^24 − 1) per count intended at gain 1?
6. Commercial licence terms for pieeg-core (information only)?
7. Written quotation: shipping to the owner's country, taxes, delivery time, warranty, returns.
