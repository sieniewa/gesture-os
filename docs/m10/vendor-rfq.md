# M10 vendor specification and quotation requests (templates — to be sent by the project owner)

**No vendor has been contacted by Claude Code, and no quotation has been received.** "Actual quotations" (M10 output 2)
can only come from the project owner sending these requests. Vendor *specifications* that could be read from vendor pages
and repositories are in `transport-capability.md`. The requests ask vendors to confirm the gaps in writing.

Fill in the bracketed fields. Do not send personal health information. Keep replies in `research/m10/quotes/` as
`<vendor>-<date>.pdf|md` (not committed if they contain personal or commercially confidential data). Then record
price/terms in `research/m10/e1a_costs.json` with `"type": "quote"` values filled and a `quote_ref`.

## 1. Common text (all vendors)

> Subject: Request for specifications and quotation — 12/16-channel monopolar surface EMG acquisition for research
>
> Dear [vendor] team,
>
> We are planning an engineering bench study (no human participants at this stage) of wrist-worn surface EMG. We need a
> system that records **12 (primary) or 16 independent monopolar channels against a common reference**, with a separate
> bias/driven-right-leg electrode, at **≥ 1,000 samples/s per channel (target 2,000)**, all channels sampled synchronously.
> Please confirm in writing, for the exact hardware revision and firmware/software version you would supply:
>
> 1. Channel count and the sampling rates that are **sustained end to end** for 12 and 16 channels, for each data link
>    (live wireless, live wired, on-device recording). Please state whether these figures are measured, and how.
> 2. Resolution, input range, input-referred noise, and every filter or processing step applied **in the device** before
>    export (hardware and digital), and whether each can be disabled or is documented exactly.
> 3. Whether raw samples can be exported without lossy compression, and the file/stream format.
> 4. Per-sample or per-packet **sequence numbers/counters** and **timestamps** (which clock, resolution), and how packet
>    loss is signalled to the host.
> 5. Typical and worst-case transport latency, and clock drift between the device and the host.
> 6. Synchronisation options: built-in IMU (rate, same clock?), trigger in/out, and synchronisation with external video.
> 7. Referencing: monopolar vs common reference, reference and bias electrode inputs, and whether two amplifier chips
>    (if used) share one reference and one sample clock.
> 8. Electrical safety documentation: regulatory status (medical device class or research-only), applicable standards and test
>    reports (e.g. IEC 60601-1 patient leakage and auxiliary current, applied-part type), isolation design,
>    battery and charging restrictions, and the instructions for use.
> 9. Price (purchase), **rental or loan** options and terms, academic pricing, lead time, warranty and support.
>
> Thank you, [name], [organisation], [country for shipping/tax].

## 2. Vendor-specific additions

| vendor / option | add these questions |
|---|---|
| **PiEEG (PiEEG-16)** | Board revision shipped today. Measured drop rate of `pieeg-server record --native --sample-rate 2000` with 16 channels on Pi 4 vs Pi 5. Do the two ADS1299 share CLK and START (sample-synchronous)? Are SRB1/reference inputs of both chips tied to one reference pin? Input protection/current limiting on electrode and bias lines? Schematic availability? What is in the 85 USD EMG kit? |
| **Starcat (HackEEG)** | Are kits shipping (not pre-order)? Is 16-channel (two stacked boards) streaming supported by any released firmware, at what rate? Bundle price for 2 boards. |
| **Mentalab (Explore Pro)** | Live Bluetooth/USB rate for **16 channels** (page says "up to 1 kHz Bluetooth, up to 8 kHz offline" without a channel count). Is USB streaming available on the 16/32-channel Explore Pro? Packet counter and drop reporting in explorepy? Is the 9-axis IMU on the same clock as ExG? Price for 16 ch with snap leads for surface EMG; rental. |
| **OT Bioelettronica (Muovi / Sessantaquattro+)** | Confirm Muovi EMG mode = 2,000 Hz, 16-bit, monopolar, 32 ch + IMU; can the in-device ~10 Hz high-pass be disabled or is it documented exactly? Sessantaquattro+ rates and resolution. Communication protocol document (packet counter, timestamps). Use with 12–16 individual snap electrodes in two rings (adapter availability). Rental/loan terms and price. |
| **TMSi (SAGA 32+/64+)** | Rate per link (docked, WiFi, fibre) at 32 ch; counter/timestamps; IMU/AUX sync; rental/loan; price. |
| **BioSemi (ActiveTwo/ActiveThree)** | Price for 16 flat-type active electrodes suitable for forearm EMG with an existing AD-box; whether a loan/demo unit is possible. |

## 3. University laboratory access request (preferred route)

> Subject: Request for short-term access to a monopolar EMG system for a bench and developer pilot
>
> Dear [lab lead],
>
> We would like to ask whether your laboratory could offer short-term access to a research-grade monopolar surface-EMG system
> (for example BioSemi ActiveTwo, TMSi SAGA or OT Bioelettronica) for (1) bench tests with test signals and phantoms and,
> after your laboratory's own safety and ethics procedures, (2) a developer-only recording of 12–16 forearm channels at
> ≥ 2 kHz. We would follow your laboratory's equipment, safety and data rules, and can offer [collaboration / facility fee /
> co-authorship terms]. Could you tell us what approvals and fees would apply?
>
> Kind regards, [name, affiliation].

## 4. Tracking

| vendor | sent (date) | reply (date) | spec gaps closed | price / terms | rental/loan |
|---|---|---|---|---|---|
| PiEEG | – | – | – | – | – |
| Starcat | – | – | – | – | – |
| Mentalab | – | – | – | – | – |
| OT Bioelettronica | – | – | – | – | – |
| TMSi | – | – | – | – | – |
| BioSemi | – | – | – | – | – |
| University lab(s) | – | – | – | – | – |
