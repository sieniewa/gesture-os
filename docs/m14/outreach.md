# M14 outreach package: send-ready R1–R4 and owner checklist

**State of every request below: DRAFT.**

- Nothing has been sent.
- Engineering cannot send messages from this environment and never marks a request as sent.
- The owner sends each message, or explicitly authorizes sending it, and then records it (step 5 of the checklist).
- These texts supersede `docs/m13/requests.md` (kept as history). The questions are the same; the wording is shorter and
  each message now has a sender block.

Restrictions in force:

- No purchase and no commitment to spend. USD 1,600 including shipping and taxes is a planning figure, not approved spending.
- Borrowing comes before buying.
- PiEEG-16 is a candidate for phantom bench tests only, not for human wear.

## Owner checklist (in order)

| # | action | time |
|---|---|---|
| 1 | Fill the sender block once: your name, "independent developer" or your organization, country and postcode, a reply email. Use an address you are comfortable sharing; nothing personal is needed beyond that | 5 min |
| 2 | **Send R2 to PiEEG first.** Its answers (clock topology, test points) decide whether the PiEEG-16 bench plan is viable and whether a logic analyser is worth buying | 5 min |
| 3 | **Send R1 to 2–3 labs near you.** Tell me your city or region and I will shortlist named labs; see "Finding recipients" for the method | 15 min |
| 4 | **Send R4 to 2–3 reviewer candidates.** It costs nothing to ask early; reviewers often have long lead times | 15 min |
| 5 | Save each sent message as PDF or .eml **outside this repository**, then record it: `cd python && python tools/m13_outreach.py record R2-quote-pieeg SENT --on YYYY-MM-DD --channel email --by owner --evidence-file <path>`. Or tell me the date, channel and file path and I will run it | 2 min each |
| 6 | **R3 is not a message yet.** Save dated, priced listings (screenshot with URL and date) for the items in R3. **Do not order anything**, and in particular no logic analyser before R2 confirms test-point access | 20 min |
| 7 | When replies arrive, paste them to me with private details removed. I check them against the questions and prepare the REPLIED / VERIFIED entries; you confirm and keep the evidence | – |
| 8 | After 7 days without a reply, send the follow-up at the end of this page once | 2 min |

**Decisions that remain yours after replies:**

- whether a verified, itemized total fits the planning figure;
- a separate acquisition authorization (H1);
- who reviews the safety case (H2).

## Recipients and channels

Checked on 2026-12-06. PiEEG's own website could not be reached from this environment, so its channels come from search
results only; confirm them on pieeg.com before sending.

| request | recipient | channel | verification |
|---|---|---|---|
| R2 | PiEEG (maker of PiEEG-16) | email **pieeg@pieeg.com** (quotes and purchase orders, per pieeg.com/shop); contact form at pieeg.com/contact | search-result summary of pieeg.com/shop. **Confirm on pieeg.com/contact** |
| R2 (purchase path only) | Elecrow marketplace listing "PiEEG-16", sold by PiEEG (United Kingdom) | elecrow.com/pieeg-16.html | page read 2026-12-06: USD 450, in stock, shield only (no Raspberry Pi, electrodes or power bank), "not a medical device", "powered from a 5 V battery (power bank) only". It states no board revision. Price and shipping must still come in the written quote |
| R1 | university labs with surface-EMG or ADS1299 equipment (biomechanics, sport science, rehabilitation, biomedical engineering, BCI/neuroscience) | lab head or lab manager email from the lab's web page | **depends on your location**: not shortlisted yet |
| R3 | logic analyser and bench items from the manufacturer or major distributors (e.g. Saleae; Digi-Key, Mouser, Farnell; Raspberry Pi approved resellers) | listings or quote forms | example only: Saleae Logic 8 lists at USD 499 (Adafruit, Jameco), 25 MS/s with 8 digital channels in use (Mouser). Meets the ≥ 16 MS/s SPI-decode requirement at 4 MHz on paper. **Not selected, not authorized** |
| R4 | independent electrical-safety reviewer: hospital clinical/biomedical engineering department, university medical-device safety expert, or an accredited IEC 60601-1 test laboratory offering consultancy (e.g. TÜV SÜD, UL Solutions, Intertek, which list IEC 60601-1 services) | contact form or engineer email | services checked on the labs' pages. Full certification testing is out of scope and likely costly; ask for a **design review / pre-assessment** of a battery-only research rig |

**Finding recipients near you (R1, R4):**

1. Search "[your city or country] university EMG lab", "biomechanics laboratory surface EMG", "neuromuscular lab" and "BCI
   lab".
2. Labs that list Delsys Trigno, Noraxon or OT Bioelettronica equipment are good loan or bench-access candidates. University
   facility pages commonly list Trigno systems.
3. For R4, ask the nearest university hospital's clinical-engineering department first: they review electrical safety
   routinely.

---

## R1: bench access or short equipment loan

> **Subject:** Request: short bench access or equipment loan for surface-EMG acquisition tests (phantom only, no participants)
>
> Dear [Dr./Prof. name],
>
> I am developing a wrist-worn gesture-sensing research prototype. Before buying hardware, I want to verify acquisition
> performance on an electrical bench, using test signals and passive phantoms only. No person will be connected at this
> stage.
>
> Would your lab be able to help with any of the following?
>
> 1. A few days of bench access to a research-grade multichannel EMG amplifier (12–16 channels, 1–2 kHz per channel,
>    simultaneous sampling).
> 2. A short loan of an ADS1299-based board (for example PiEEG-16 or OpenBCI), if you have one.
> 3. A short loan of a logic analyser (8 channels, ≥ 16 MS/s) or mixed-signal oscilloscope, a battery-powered signal
>    generator, and a multimeter.
> 4. Advice on your institution's electrical-safety review process for research devices.
>
> The tests are 30-minute continuity runs, noise with shorted inputs, gain and channel order, frequency response,
> crosstalk, common-mode rejection, latency and inter-chip timing. I bring my own phantoms and analysis software, can share
> the written protocol in advance, will cover reasonable costs and will acknowledge your lab.
>
> Any later work with people would happen only after an independent electrical-safety review and the relevant approvals. I
> am not asking for that now.
>
> Kind regards,
> [name] · [independent developer / organization] · [city, country] · [reply email]

## R2: PiEEG-16 written quotation and technical questions

> **Subject:** Written quotation and technical questions: PiEEG-16 (1 unit, bench use)
>
> Dear PiEEG team,
>
> Please send a written, itemized quotation for one PiEEG-16 shield delivered to [country, postcode]. Please include
> shipping, taxes, VAT or import duties, delivery time, warranty and returns. Before ordering, I would be grateful for
> answers to these questions:
>
> 1. **Revision:** which board revision ships today, how it is marked on the PCB, and whether anything has changed since
>    the published V1.1 documentation.
> 2. **Clock topology:** for that revision, the complete conversion-clock path of both ADS1299:
>    - the oscillator (part and frequency), or whether each chip runs on its internal oscillator;
>    - what connects to each chip's CLK pin, and whether chip 1's clock output drives chip 2;
>    - the CLKSEL pin state of each chip;
>    - the intended CLK_EN (CONFIG1) setting. The PiEEG-16 code sets CLK_EN = 0 on both chips, while the PiEEG-24 code
>      enables it on chip 1.
> 3. **START wiring:** is each chip's START pin tied low, driven by a GPIO, or common to both? The PiEEG-16 code starts the
>    chips with separate START commands, chip 2 at least 10 ms after chip 1. Are the two chips intended to sample
>    simultaneously, and if so, how?
> 4. **Schematic:** is a schematic available, publicly or under NDA to an independent electrical-safety reviewer?
> 5. **Timing access:** are DRDY, CS, START and SCLK of both chips reachable on test points or headers for a logic
>    analyser? A photo or drawing would help.
> 6. **Acquisition software:** the supported software and version for 16 channels at 2 kSPS (pieeg-core version, OS image,
>    Raspberry Pi 4 or 5), the recommended SPI clock, your measured drop rate, and whether per-sample DRDY timestamps or
>    sequence counters are available.
> 7. **Decode scale:** is 4.5 V / (2^24 − 1) per count intended at gain 1? The ADS1299 data format gives
>    2·VREF / gain / 2^24.
> 8. **Protection and limitations:** any series current limiting or other protection on the electrode, SRB1 and BIAS lines,
>    and any documented limitations. Please also send the safety guide and liability notice linked from the Elecrow listing.
> 9. **Licence:** commercial licence terms for pieeg-core, for information only.
>
> I understand that PiEEG-16 is not a medical device, has no patient isolation, and must be powered from a battery only.
> This unit would be used for bench tests with phantoms only.
>
> Kind regards,
> [name] · [independent developer / organization] · [city, country] · [reply email]

## R3: quotations or dated listings for the remaining bench items

Not a message. Collect a written quote, or a dated, priced listing (screenshot with URL and date, shipping and taxes
included), for each item that is not owned or borrowed:

- Raspberry Pi 4 (4 GB) or the model PiEEG names in its R2 answer;
- microSD;
- cooling;
- two 5 V / 3 A power banks;
- USB cable;
- battery-powered signal source;
- phantom parts (resistors, connectors);
- wiring;
- a logic analyser meeting `docs/reports/m12-logic-analyser-requirements.md`.

Rules:

- **Do not order a logic analyser** until R2 (or inspection of a delivered board) confirms that DRDY, CS, START and SCLK are
  reachable (H0.test_points). Any analyser must then pass the LA0 acceptance test before use.
- Nothing is ordered until you give the separate acquisition authorization.

## R4: independent electrical-safety reviewer

> **Subject:** Request: independent electrical-safety review of a battery-powered research EMG rig (before any human use)
>
> Dear [name / team],
>
> I am preparing a battery-powered research rig for surface EMG on the forearm, initially for developer-only use. It uses a
> PiEEG-16 board (two TI ADS1299) on a Raspberry Pi powered from a power bank. The manufacturer states that the board is
> not a medical device, has no patient isolation, and must be battery-powered. Before anyone wears it, I need an
> independent review of the exact configuration and a written decision.
>
> I would ask you to assess whether the missing patient isolation is acceptable for this configuration:
>
> - battery-only operation;
> - specified cabling, enclosure and electrodes;
> - all bench instruments and USB connections removed while worn;
> - leakage and auxiliary currents measured in the wear configuration.
>
> My bench acquisition tests (noise, timing, continuity) say nothing about human safety, and I do not treat them as
> approval. I am not asking for full certification testing.
>
> Could you tell me:
>
> 1. whether you can review such a device, and your relevant qualifications;
> 2. which documents you need. I can provide a configuration record, register settings, a block diagram, bench results and
>    my safety checklist. The board schematic is not published; I have asked the manufacturer;
> 3. which measurements you would perform (leakage, auxiliary current, fault conditions, thermal) and with what equipment;
> 4. which changes you would expect (for example current limiting, bias configuration, enclosure or leads);
> 5. cost, timeline, the form of your sign-off, its validity, and what changes would void it;
> 6. whether you would advise on reference and bias electrode placement.
>
> Kind regards,
> [name] · [independent developer / organization] · [city, country] · [reply email]

## Follow-up (once, after 7 days)

> **Subject:** Re: [original subject]
>
> Dear [name], I am following up on my message of [date] below. A short answer, even "not possible", would help me plan.
> Thank you. [name]
