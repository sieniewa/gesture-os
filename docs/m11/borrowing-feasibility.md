# M11 university borrowing / rental feasibility

**Status: BLOCKED on owner contact. No laboratory or vendor has been contacted. No institution or person is named here as a
contact, because none has been identified or agreed.** The request text below is ready to send.

## What borrowing would give

| route | what | benefit | open questions |
|---|---|---|---|
| L1: bench time on a lab's research-grade monopolar EMG system (BioSemi ActiveTwo, TMSi SAGA, OT Bioelettronica Muovi/Sessantaquattro+) | reference acquisition (design A) | documented 2 kHz path; existing electrical-safety process | access terms, supervision, cost, data ownership |
| L2: loan of a PiEEG-16 (or equivalent ADS1299 board) a lab already owns | B1 bench test without purchase | runs T1–T14 on the same hardware | which revision; insurance |
| L3: rental from a vendor (M10 RFQs) | A system for weeks | no purchase | price on request |
| L4: lab bench instruments (scope, generator) for a day | improves T1–T8 | cheap | access |

The directive prefers L1 because it brings a validated system and an institutional safety process. M10 put the cost of A-lab
or A-rent at USD 35–140 plus a quote.

## Where to ask (categories, not contacts)

Ask university labs whose work involves surface EMG or EEG acquisition:
- biomedical engineering;
- rehabilitation engineering;
- biomechanics and sports science;
- neuroscience and BCI labs;
- prosthetics research.

Departments with a clinical engineering unit can also advise on the electrical-safety review (`safety-review-pathway.md`).

## Feasibility assessment

| factor | assessment |
|---|---|
| likelihood a lab has suitable equipment | plausible for EMG/biomechanics labs; unknown until asked |
| bench-only use first | low risk for the lab: no participant, phantoms only |
| body contact later | under the lab's own approval process plus our independent review and owner authorization; never assumed |
| timeline | unknown (typically weeks for agreements) |
| cost | unknown; M10 range plus a quote |
| data | bench recordings belong to the project unless agreed otherwise; no participant data at this stage |

**Result: feasibility is UNKNOWN.** It becomes known only after the owner sends the request. If no answer arrives within
the owner's chosen deadline, proceed with the B1-bench purchase decision.

## Request text (owner to send; adapt names and addresses)

> Subject: Request for bench access to a surface-EMG acquisition system (phantom tests only)
>
> We are a small research project developing wrist-worn gesture sensing. Before buying hardware we want to verify acquisition
> performance on an electrical bench with test signals and passive phantoms only; no person will be connected.
>
> We would be grateful for (a) a few days of bench access to a research-grade monopolar EMG system (16 channels at 2 kHz), or
> (b) a short loan of an ADS1299-based board such as PiEEG-16 if your lab has one, and (c) advice on your institution's
> electrical-safety review process for research devices.
>
> Our tests: 30-minute continuity runs with a low-frequency sine, noise floor with shorted inputs, gain/skew, frequency
> response, crosstalk, common-mode rejection and latency. We bring our own phantoms and analysis software and can share the
> protocol in advance. We can cover reasonable costs and acknowledge your lab.
>
> Any later work with people would happen only under your institution's approval process and an independent electrical-safety
> review. We are not asking for that now.

Track replies in `docs/m10/vendor-rfq.md` §4.
