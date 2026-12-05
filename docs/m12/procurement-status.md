# M12 H0 procurement readiness: status, budget and hardware alternatives

**Status as of 2026-12-05.**

- Nothing has been purchased, borrowed or quoted. No supplier, laboratory or reviewer has been contacted by the
  engineering side.
- Purchases are **not authorized** (directive M12). B1-min is the preferred candidate, subject to owner approval, with a
  maximum of **USD 1,600 including shipping and taxes**.
- Records:
  - status: `research/m12/h0_procurement_status.json`;
  - gate sequence: `research/m12/hardware_gates.json`;
  - evaluator: `gesture_os/sensing/hgates.py`;
  - request texts: `requests.md`.

## 1. Requests: drafts vs sent

| request | what | state | sent | response |
|---|---|---|---|---|
| R1 | university loan / bench access (research-grade amplifier, ADS1299 board, logic analyser or MSO, signal generator) | **DRAFT** | no | – |
| R2 | written itemized quote for PiEEG-16 + 9 technical questions (revision, clock, START, schematic, test points, native limits, decode scale, protection, licence) | **DRAFT** | no | – |
| R3 | quotes or dated priced listings for the remaining required items | **DRAFT** | no | – |
| R4 | intake to candidate independent electrical-safety reviewers, incl. the independent assessment of the missing patient isolation | **DRAFT** | no | – |

Only the owner sends these and records `sent_on` and `channel` in the status file. `hgates.h0_status()` reports drafts,
sends and answers separately.

## 2. H0 checklist (directive §1 "before payment")

| item | state | evidence / next action |
|---|---|---|
| university borrowing | OPEN | R1 ready (owner) |
| written itemized quotes | OPEN | R2/R3 ready; listings only so far (M11b, 2026-12-05: PiEEG-16 450 USD at Elecrow, in stock) |
| exact PiEEG-16 revision | OPEN | asked in R2; photograph the silkscreen on delivery |
| native acquisition capabilities and limits | DOCUMENTED FROM SOURCE | `research/m11/pieeg_native_path.json` (C1–C20); `timing-sync.md` §1: CLK_EN = 0 on both chips, separate START opcodes; clock sharing, START pin and schematic undocumented. Supplier part asked in R2; only the bench verifies |
| instruments that could replace purchases | CHECKLIST READY | §3 below (owner fills) |
| qualified independent electrical-safety reviewer | OPEN | categories and requirements in `docs/m11/safety-review-pathway.md` §2; R4 ready; nobody identified or contacted |
| logic analyser resolves DRDY, START, CS, SPI | PAPER ONLY | `docs/reports/m12-logic-analyser-requirements.md`: ≥ 1 MS/s timing, ≥ 16 MS/s SPI decode at 4 MHz, LA0 acceptance test. START test point undocumented. No item selected |
| owner cost review | OPEN | owner decision against the 1,600 USD NTE |

**H0 = OPEN.** Seven items are open; all four requests are drafts.

## 3. Existing-instrument substitution checklist (owner fills)

| item | purchase-request line (USD, listing/estimate) | owner already has? | lab can lend? | buy | requirement to check |
|---|---|---|---|---|---|
| Raspberry Pi 4 (4 GB) or Pi 5 | 85–135 | ☐ | ☐ | ☐ | Pi 4 or Pi 5 (docs); record model and serial |
| microSD 32 GB A2 | 10–20 | ☐ | – | ☐ | ≥ 16 GB (vendor minimum) |
| 2 × power bank 5 V / 3 A | 50–120 (pair) | ☐ | – | ☐ | vendor spec; battery-only |
| short thick USB cable | 5–15 | ☐ | – | ☐ | – |
| battery-powered signal source | 30–250 | ☐ | ☐ | ☐ | 7.3 Hz + 100 Hz two-tone or sine/chirp/square, battery-powered |
| logic analyser | 10–45 | ☐ | ☐ | ☐ | ≥ 8 ch, ≥ 16 MS/s sustained, 3.3 V; passes LA0 |
| multimeter (optional) | 0–40 | ☐ | ☐ | ☐ | resistor and attenuator checks |
| oscilloscope (optional) | 0–600 | ☐ | ☐ | ☐ | battery-powered or lab scope, bench only |
| laptop | existing | ☐ | – | – | battery during T1/T6 |
| PiEEG-16, cooling, phantoms, wiring | 450 + 10–30 + 50–160 + 10–25 | – | ☐ (PiEEG loan, R1 b) | ☐ | revision in writing |

## 4. Budget (computed by `hgates.budget_scenarios`, from the M11b listings and estimates)

| scenario | replaced by owned or borrowed items | expected purchase (USD) | high + 25 % contingency, rounded up to 100 | within the 1,600 cap |
|---|---|---:|---:|---|
| S0 buy all required | none | 710–1,250 | 1,600 | yes |
| S1 owner has Pi, microSD, power banks, cable | 4 items | 560–960 | 1,200 | yes |
| S2 S1 + borrowed signal source and logic analyser | 6 items | 520–665 | 900 | yes |
| S3 full loan of a research-grade system (L1) | B1 deferred | 0 for the bench stage | – | – |

- The approved cap stays the owner's 1,600 USD not-to-exceed, including shipping and taxes. A scenario only lowers the
  expected spend.
- Optional items (multimeter, scope, IMU, up to 680 USD) and the safety review are outside the cap. The review is not
  needed for a bench-only purchase.
- No quotation has been received, so none of these amounts is verified.

## 5. Hardware alternatives (updated with the M12 timing fallback hierarchy)

| option | role | cost basis | status |
|---|---|---|---|
| B1-min: PiEEG-16 + Raspberry Pi, battery-only | bench candidate | 710–1,250 USD (listings/estimates), NTE 1,600 | **preferred candidate, subject to owner approval**; inter-chip sync undocumented (`timing-sync.md`) |
| B1 hardware clock/START synchronization (F2) | fix for a B1 timing failure | unknown; needs supplier documentation and reviewer approval | **investigate**; no board modification authorized |
| B1 single chip ≤ 8 ch (F3) | reduced-scope experiment | no extra cost | permitted only as `REDUCED_SCOPE_8CH`; never counts towards 12/16 ch |
| A: borrowed research-grade amplifier (F4, L1) | reference / B1 replacement | 0 + lab conditions; M10 A-lab/A-rent 35–140 USD + quote | **preferred alternative if B1 fails**; R1 draft |
| B2: 2 × HackEEG (F5) | fallback | 1,390–2,690 USD (M10, unverified), 16-ch firmware needed | **not approved** without its own synchronization proof |
| OpenBCI Cyton + Daisy | – | 1,999–2,499 USD | **NO-GO** (16 ch at 125 Hz; M10) |

## 6. What passing H0 does not do

- It does not purchase anything: the owner decides separately.
- It verifies nothing about timing, noise or drop rate. That is H1, on the bench.
- It approves nothing for body contact. That is H2, including the reviewer's independent assessment of PiEEG-16's missing
  patient isolation (checklist item S12.1). "Passing data-acquisition tests is not human-use approval."
