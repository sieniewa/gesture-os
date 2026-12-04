# M10 go/no-go recommendation: a safe research rig for E1a

**Status: recommendation to the project owner and the architect. It is not a purchase authorization, and nothing has been
purchased, borrowed or worn.** The directive does not authorise purchases, body contact, human testing or recruitment;
each needs separate authorization.

## Completion criterion: where M10 stands

> "M10 is complete when a specific purchasable acquisition system has been verified, its risks and costs are understood, and
> it is ready for an independent pre-wear safety review."

| element | status | evidence |
|---|---|---|
| specific purchasable system | **PiEEG-16 + Raspberry Pi 4/5, battery-only, native 2 kHz local capture (configuration B1)**. Listed in stock at USD 450 (Elecrow, 2026-12-04) | `transport-capability.md`, `cost-comparison.md` |
| verified data path | **documentation-level only (CANDIDATE).** The vendor software documents the complete 16-ch, 2 kHz capture path (PiEEG-server 0.52.1 `--native --sample-rate 2000`; pieeg-core 0.5.1 per-sample sequence numbers). **No bench measurement exists**, because buying or borrowing hardware is not authorised. The bench protocol, proposed gates and analysis code are ready and validated on synthetic sessions | `transport_options.json`, `e1a-bench-protocol.md`, `bench_gates.json`, `docs/reports/m10-bench-synthetic.md` |
| risks understood | yes: technical (below), safety (`safety-review-package.md`), statistical (`e1-statistical-evaluation.md`) | this file |
| costs understood | B1 USD 925–2,075 total known (bench stage 710–1,235); B1-min USD 695–1,195; specialist safety review, shipping and taxes excluded and quoted separately; vendor quotations **not yet requested** (owner action; templates ready) | `cost-comparison.md`, `vendor-rfq.md` |
| ready for an independent pre-wear safety review | **package ready**: reviewer requirements, 10 areas / 22 checklist items, pre-wear verification plan V0–V9 with hold points, sign-off template; software wear gate blocks body recordings without a human sign-off. The review itself needs a configured device, so it follows the bench stage | `safety-review-package.md`, `safety_checklist.json`, `pre-wear-verification.md` |

**Reading.** M10 is complete to the extent possible without hardware. The last step of the criterion, a bench-verified path,
needs one of two owner decisions: authorise the B1-min bench kit purchase, or obtain a loaned system.

## Recommendation

1. **GO (requested decision): authorise purchase of the B1-min bench kit only.**
   - Contents: PiEEG-16, Raspberry Pi, test-signal source, phantoms. USD 695–1,195 before shipping and taxes.
   - Purpose: E1a bench and phantom verification only (tests T1–T11). No electrodes on skin and no body contact.
   - Why this option:
     - It is the only option with a documented complete path at 16 ch × 2 kHz.
     - It is the lowest cost, in stock and battery-only.
     - It leaves the ~USD 3,000 planning target room for the safety review and wear-stage items.
2. **GO (parallel, preferred by the directive): ask for university laboratory access or a loan** of a research-grade monopolar
   system (BioSemi ActiveTwo, TMSi SAGA or OT Bioelettronica Muovi) as the reference (design A).
   - The owner sends the RFQs and lab request in `vendor-rfq.md`; no vendor has been contacted.
   - A lab system also brings an existing electrical-safety process.
3. **Proceed to wear only after all of the following, in order:**
   - B1 passes the bench gates at the required rate (2 kHz target; 1 kHz minimum stated explicitly, never reduced to pass) at
     12 and 16 channels;
   - the pre-wear verification V0–V9 is complete;
   - an independent, qualified reviewer signs the checklist for that exact device configuration;
   - the owner separately authorises body contact.

   The software enforces this order (`safety_gate.wear_permitted`, `SessionRecorder(contact="body")`).
4. **NO-GO**

   | option | reason |
   |---|---|
   | OpenBCI Cyton + Daisy (M9 design B as specified) | 125 Hz RF streaming / 250 Hz SD |
   | Cyton + Daisy WiFi shield | discontinued |
   | single HackEEG | 8 channels |
   | BioSemi purchase | USD ~19–22k |
   | Mentalab Explore Pro purchase | not until the vendor confirms ≥ 1 kHz streaming at 16 channels (documented only as "up to 1 kHz Bluetooth") |
   | HackEEG ×2 (B2) | fallback only: needs 16-channel firmware work and verification |

5. **Stop rule for B1.** If B1 fails continuity (BG1a/BG1b) at the 1 kHz minimum with 12 channels, stop B1. Recommend a
   borrowed research-grade system (A) or B2, per the directive.

## B1 risks and how the bench addresses them

| risk | consequence | control |
|---|---|---|
| no published end-to-end measurement of the native 2 kHz path | the path may drop samples | T3 (≥ 30 min at 1 and 2 kHz, 12 and 16 ch), BG1a/BG1b |
| DRDY edge-queue overflow in the kernel is invisible to the software sequence counter | silent sample loss | phase-continuity test on a 7.3 Hz sine (detects drops up to ~137 samples at 2 kHz) |
| two ADS1299 chips | inter-chip skew and sync | T2 skew (BG7), shared clock/START check |
| wall-clock timestamps in pieeg-core | drift / jumps | `ClockSync` drift audit (BG2), monotonic host timestamps in `emg-session@2` |
| no galvanic isolation (vendor statement); research board, not a medical device | electrical safety depends on battery-only operation and the review | battery-only, no charging while worn, no mains-referenced instrument connected while worn, independent review and sign-off before any wear |
| experimental software (pieeg-core "early development", AGPL-3.0) | behaviour changes between versions | versions pinned in every session record; licence noted for research use |
| dry vs gel electrodes | dry performance unknown | RC1 (gel vs dry, identical placement), never pooled |

## What the M10 software studies say about E1 (offline, R1-signal; not E1 evidence)

**Calibration** (`calibration-experiments.md`):

- After re-donning, one example per gesture recovers about 91 % participant-mean trial accuracy with 12 monopolar wrist
  channels, on both the locked day-29 test and the held-out participants.
- That is ≥ 90 % as a point estimate, but not at the lower confidence bound, and not for every participant. Two to three
  examples reach 94–96 %, but take 80–120 s of holds.
- Previous-session data must be down-weighted: pooling caused negative transfer with the derived bipolar montage.

**Interaction safeguards** (`interaction-safeguards.md`):

- On held-out participants, development-selected rejection plus one-shot logic cut unintended command opportunities from
  644 to 105 per replayed hour, with 82 % vs 86 % of command episodes succeeding.
- Unintended activations rose from 18.5 to 37 /h, so activation needs its own safeguard.
- All configurations remain 2–3 orders of magnitude above the A2 rate.
- Real false-activation rates can only come from registered E1b observation periods with background activity. These start in
  shadow mode, with the dispatcher disabled.

## Owner actions requested

1. Decide on the B1-min bench kit purchase (GO recommended), or decline and pursue a loan only.
2. Send the RFQs and the university lab-access request (`vendor-rfq.md`).
3. Identify a candidate independent reviewer (requirements in `safety-review-package.md`) so that the review can be
   scheduled once the bench stage passes.
