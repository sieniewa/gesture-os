# M13 request texts: send-ready (the owner sends; nothing has been sent)

> Superseded for sending by `docs/m14/outreach.md` (same questions, shorter, with sender blocks). Kept as history.

**State of every request below: DRAFT.**

- These texts supersede `docs/m12/requests.md` (kept as history). R2 now asks for the complete clock topology, timing access
  and supported acquisition software (directive M13 §6 H0).
- The engineering side cannot send messages from this environment and never marks a request as sent. The owner sends, or
  explicitly authorizes sending each request.
- Fill in the bracketed fields. Do not paste credentials or private data.

## 0. After sending, and after each reply

Tell Claude Code the date and channel, or run the tool yourself. Keep the sent message and any reply (PDF or .eml) **outside
the repository**; only its SHA-256 is recorded.

| state | what to record | command |
|---|---|---|
| SENT | date, channel, `owner` or `authorized_by_owner` (+ authorization reference), evidence | `python tools/m13_outreach.py record R2-quote-pieeg SENT --on YYYY-MM-DD --channel email --evidence-file /outside/repo/sent.pdf` |
| REPLIED | reply date, one-line summary, evidence | `... record R2-quote-pieeg REPLIED --on YYYY-MM-DD --summary "..." --evidence-file /outside/repo/reply.pdf` |
| VERIFIED | which questions were answered and checked | `... record R2-quote-pieeg VERIFIED --on YYYY-MM-DD --items "Q1 revision" "Q2 clock topology"` |

- Without a saved copy, `--statement-on YYYY-MM-DD --ref "..."` records your statement instead. Reports label it as weak
  evidence.
- A claimed state without its evidence is refused by the tool and reported as a record error (`hgates.validate_outreach`).
- Written quotes go into `quotes` (`written: true`, total including shipping and taxes). Only VERIFIED written quotes produce
  a confirmed total (`hgates.confirmed_cost`). A confirmed total is not an authorization to pay.

## 1. Loan or bench-access request (R1)

> Subject: Request for bench access or a short equipment loan for surface-EMG acquisition tests (phantom only, no participants)
>
> We are a small research project on wrist-worn gesture sensing. Before buying any hardware, we want to verify acquisition
> performance on an electrical bench with test signals and passive phantoms only. No person will be connected at this stage.
>
> We would be grateful for any of the following:
>
> - (a) a few days of bench access to a research-grade monopolar EMG amplifier (12–16 channels, 1–2 kHz per channel,
>   simultaneous sampling);
> - (b) a short loan of an ADS1299-based board (for example PiEEG-16) if your lab owns one;
> - (c) a short loan of bench instruments: a logic analyser (8 channels, at least 16 MS/s) or a mixed-signal oscilloscope, a
>   battery-powered signal generator, and a multimeter;
> - (d) advice on your institution's electrical-safety review process for research devices.
>
> Our tests run on the phantom only:
>
> - 30-minute continuity runs;
> - noise with shorted inputs;
> - gain and channel order;
> - frequency response, crosstalk and common-mode rejection;
> - latency;
> - inter-chip timing (data-ready and chip-select edges captured with the logic analyser).
>
> We bring our own phantoms and analysis software and can share the protocol in advance. We can cover reasonable costs and
> will acknowledge your lab.
>
> Any later work with people would happen only under your institution's approval process and an independent electrical-safety
> review. We are not asking for that now.

## 2. Written quotation and technical questions for PiEEG-16 (R2)

> Subject: Request for a written quotation and technical information — PiEEG-16 (1 unit)
>
> Dear PiEEG team,
>
> Please send a written, itemized quotation for one PiEEG-16 shield, including shipping to [country/postcode], taxes, VAT or
> import duties, delivery time, warranty and returns. Before ordering, we would also appreciate answers to the following:
>
> 1. **Revision:** which PiEEG-16 board revision ships today, how it is marked on the PCB, and whether anything has changed
>    since the published V1.1 documentation.
> 2. **Clock topology:** for that revision, please describe the complete conversion-clock path of both ADS1299:
>    - the oscillator (part, frequency) or whether each chip uses its internal oscillator;
>    - what is connected to each chip's CLK pin, and whether chip 1's CLK output drives chip 2;
>    - the CLKSEL pin state of each chip;
>    - the intended CLK_EN (CONFIG1) setting of each chip. Your PiEEG-24 code enables CLK_EN on chip 1 for a shared CLK net;
>      the PiEEG-16 code sets CLK_EN = 0 on both chips.
> 3. **START wiring:** is each chip's START pin tied low, connected to a GPIO, or common to both chips? The PiEEG-16 code
>    starts the chips with separate START opcodes, chip 2 at least 10 ms after chip 1. Are the two chips intended to sample
>    simultaneously, and if so, how?
> 4. **Schematic:** is a schematic available, publicly or under NDA to an independent electrical-safety reviewer?
> 5. **Timing access:** are DRDY, CS, START and SCLK of both ADS1299 accessible on test points or headers for a logic
>    analyser? If so, where (a photo or drawing would help)?
> 6. **Acquisition software:** which software and version you support for 16 channels × 2 kSPS (pieeg-core version, OS
>    image, Raspberry Pi 4 or Pi 5), the SPI clock you recommend for that rate, your measured drop rate, and whether
>    per-sample DRDY timestamps or sequence counters are exposed.
> 7. **Decode scale:** is 4.5 V / (2^24 − 1) per count intended at gain 1? The ADS1299 data format gives 2·VREF / gain / 2^24.
> 8. **Protection and limitations:** series current limiting or other protection on the electrode, SRB1 and BIAS lines, and
>    any documented limitations of the board.
> 9. **Licence:** commercial licence terms for pieeg-core, in case they are ever needed (information only).
>
> We understand PiEEG-16 is not a medical device, has no patient isolation, and is not certified for use on people. This
> purchase would be for bench tests with phantoms only.

## 3. Quotations for the remaining required items (R3)

- Request a written quotation, or save a dated, priced listing (screenshot with URL and date), for each required item not
  covered by owned or borrowed equipment (§3 of `docs/m12/procurement-status.md`):
  - Raspberry Pi 4 (4 GB);
  - microSD;
  - cooling;
  - power banks (5 V / 3 A);
  - USB cable;
  - battery-powered signal source;
  - phantom parts;
  - wiring;
  - a logic analyser meeting `docs/reports/m12-logic-analyser-requirements.md`.
- Include shipping and taxes.
- Any analyser chosen must meet the requirements table and then pass LA0. The directive approves an analyser for the bench
  plan, not a specific item.
- **Do not order a logic analyser until R2 (or an inspection of the delivered board) confirms that DRDY, CS, START and SCLK
  are accessible** (checklist item H0.test_points).

## 4. Electrical-safety reviewer intake (R4)

> Subject: Request for an independent electrical-safety review of a battery-powered research EMG rig (before any human use)
>
> We are preparing a battery-powered research rig for surface EMG on the forearm, for developer-only use at first. It uses a
> PiEEG-16 board (two TI ADS1299) on a Raspberry Pi powered from a power bank. The manufacturer states that the board has
> **no patient isolation circuitry**, is not a medical device, and is not certified for use with the human body. Before anyone
> wears it, we need an independent review of the exact configuration and a written decision.
>
> Specifically, we ask for an independent assessment of whether the missing patient isolation is acceptable for this
> configuration:
>
> - battery-only operation;
> - the specified cabling, enclosure and electrodes;
> - all bench instruments and USB connections removed;
> - leakage and auxiliary currents measured on the device in its wear configuration.
>
> Our bench data-acquisition tests (noise, timing, continuity) say nothing about human safety, and we do not treat them as
> approval.
>
> Could you tell us:
>
> 1. whether you can review such a device, and your qualifications;
> 2. which documents you need. We can provide a configuration record, register settings, a block diagram, bench results and
>    our checklist (M10 + M11 + M12 items). The board schematic is not published; we are asking the manufacturer;
> 3. which measurements you would perform (leakage, auxiliary current, fault insertion, thermal) and with what equipment;
> 4. what changes you would expect (for example current limiting, bias configuration, enclosure, leads);
> 5. cost, timeline, the form of your sign-off, its validity period, and what changes void it;
> 6. whether you would advise on reference and bias electrode placement.
