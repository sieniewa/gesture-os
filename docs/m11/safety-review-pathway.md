# M11 electrical-safety review pathway (preparation only)

**No reviewer has been identified or contacted, and no identity is invented here. Nothing in this repository is a
certification; AI-generated documentation is not a safety assessment.** `safety_gate.wear_permitted` stays false. It can
only become true with:
- a human-signed sign-off by an independent qualified reviewer that covers the exact device configuration, with every item
  of `research/m10/safety_checklist.json` plus `research/m11/safety_checklist_addendum.json` (S11.1–S11.6) passed;
- the owner's separate body-contact authorization.

## 1. Manufacturer statements (quoted, docs.pieeg.com PiEEG-16 safety and specification pages, updated 2026-12-01)

- "PiEEG-16 is not a medical device and has not been certified by any regulator for use with the human body."
- "PiEEG-16 has no patient isolation circuitry."
- "Full galvanic isolation from the mains depends entirely on running from a battery."
- Specification: "Isolation | None. Battery operation is required."
- The page lists a wall charger, a mains-powered monitor and USB/Ethernet to a mains-powered computer as "Never".
- "Charge the power bank before the session, never during it."

**These instructions are necessary but are not evidence of electrical safety.** The battery-only instruction is treated as a
vendor condition, not as a review result.

## 2. Who can review (requirements from M10, no identity)

Requirements:
- a qualified biomedical or electrical instrumentation engineer;
- experience with medical electrical equipment or research devices applied to people;
- able to measure patient leakage and auxiliary currents;
- independent of the project.

Candidate categories to approach (owner action):

| category | typical strengths | likely limits |
|---|---|---|
| hospital clinical engineering / biomedical engineering department | routine electrical-safety testing of medical equipment, leakage measurement instruments | may only test certified equipment; research devices by arrangement |
| university biomedical / electrical engineering department running human EMG/EEG studies | institutional process for research devices on people | may require their own ethics/approval pathway |
| accredited test laboratory offering IEC 60601-1 testing | formal measurements and reports | cost; full compliance testing is out of scope (and not claimed) |
| independent registered/chartered engineer with medical-electrical experience | flexible, configuration-specific review | verify qualifications and insurance |

IEC 60601-1 may inform the review. Compliance is never claimed from selected numerical leakage values.

## 3. Intake request (owner to send to candidate reviewers)

> We are preparing a battery-powered research rig for surface EMG on the forearm (developer-only at first). It uses a
> PiEEG-16 board (two TI ADS1299, no isolation, not a medical device) on a Raspberry Pi powered from a power bank. Before
> anyone wears it we need an independent electrical-safety review of the exact configuration and a written decision.
>
> Could you tell us: (1) whether you can review such a device, and your qualifications; (2) which documents you need
> (we can provide a configuration record, register settings, block diagram, bench results, our checklist; the board schematic
> is not published, we are asking the vendor); (3) which measurements you would perform (leakage, auxiliary current, fault
> insertion, thermal) and with what equipment; (4) what you would expect us to change (e.g. current limiting, bias
> configuration, enclosure, leads); (5) cost, timeline, the form of your sign-off, its validity period and what changes void
> it; (6) whether you would advise on reference/bias electrode placement.

Attach to the request:
- `docs/m10/safety-review-package.md`;
- `research/m10/safety_checklist.json` + `research/m11/safety_checklist_addendum.json`;
- `docs/m10/pre-wear-verification.md`;
- `docs/m11/compatibility.md`;
- the configuration record.

## 4. Configuration facts the reviewer needs (from vendor source and docs; not verified on hardware)

| topic | fact | evidence |
|---|---|---|
| reference | SRB1 connected to all inverting inputs of both chips (MISC1 = 0x20): monopolar channels referenced to one REF electrode | pieeg-core `acquisition.rs` l.384; docs register table |
| bias | bias buffer on, internal bias reference (CONFIG3 = 0xFF); no channel feeds the bias amplifier (BIAS_SENSP/N = 0x00): the bias electrode is driven towards mid-supply without common-mode feedback | `acquisition.rs` l.377–380 |
| current limiting | series resistance / protection on electrode, SRB1 and BIAS lines: **not documented** | docs: "not stated"; vendor question |
| lead-off | disabled (LOFF = 0): no lead-off excitation current on the native path | `acquisition.rs` l.378–383 |
| gain | 1 on all channels | `acquisition.rs` l.389 |
| analogue supplies | "Ultra-low-noise ±2.5 V analog supplies" (LT3042 × 2, LT3094) | docs connections page |
| bias persistence | the ADC keeps its configuration (incl. the bias drive) after a software crash until power-off | ADS1299 behaviour; pieeg-core configures once at start |
| power | 5 V / 3 A power bank through the Pi | docs |

## 5. Reference / bias configurations: candidates only (placement stays UNDECIDED)

These configurations are written for the reviewer to weigh. **None is approved, and nothing here instructs anyone to place
contacts on the body.** The olecranon and the ulnar styloid are not approved as fixed locations.

| id | REF (SRB1) | BIAS | signal considerations | safety considerations for the reviewer |
|---|---|---|---|---|
| RB-1 | electrically quiet bony site on the same forearm | second bony site on the same forearm | conventional for forearm sEMG; GRABMyo site unknown | all current paths on one limb |
| RB-2 | bony site on the same forearm | not connected (bias drive powered down: needs a modified configuration) | more mains interference (T6 decides) | removes the only actively driven body connection |
| RB-3 | same-limb site proximal (upper forearm) | same-limb site distal | larger REF-to-electrode distance, more crosstalk | one limb |
| RB-4 | contralateral wrist | same forearm | more common-mode pickup | the path between the two arms crosses the thorax: reviewer to decide whether acceptable at all |

The decision belongs to the reviewer and the architect. It is recorded as checklist item S11.4. The software layout files keep
`reference`/`bias` placement fields UNDECIDED until then.

## 6. Fault conditions to review (input to S2 / S11.3)

| fault | possible consequence | existing control | open |
|---|---|---|---|
| software crash or Pi freeze | bias drive stays active; data stop | dispatcher disabled; acquisition fault → stop | power-off procedure; does the bias output current stay limited? |
| power bank failure or overheating | heat; voltage transients | quality bank, no pass-through charging | bank model in the configuration record |
| accidental mains connection (HDMI monitor, USB to a charging laptop, Ethernet) | mains-referenced path through the electrodes | battery-only rule; WiFi-only data | physical interlocks / port covers (S1.3) |
| lead shorted to BIAS or REF | DC/AC current through the skin | – | current limiting values (S4.1, S11.4) |
| gel bridge between electrodes | signal short; altered current paths | electrode spacing | procedure |
| broken lead, exposed conductor | contact with other conductors | inspection before use | strain relief, break-away (S5.2) |
| ESD on the leads | front-end damage | – | reviewer |
| wet environment / sweat | lowered skin impedance | – | session limits |

## 7. Draft procedures (PROPOSED for review; not approved, not for use)

**Safe operating procedure (draft).**
1. Before the session:
   - power bank charged and disconnected from any charger;
   - no cable from the rig to any mains-powered device;
   - charger out of reach;
   - visual inspection of leads and electrodes;
   - configuration record matches the signed configuration;
   - a second person present.
2. During the session:
   - no charging;
   - no cable changes while worn;
   - stop on discomfort, warmth, tingling, skin irritation or any fault message;
   - session duration within the reviewer's limit.
3. After the session: power off, remove electrodes, inspect the skin, log the session.

**Emergency removal and shutdown (draft).**
1. Stop: the wearer or the operator says "stop".
2. Remove: release the band or leads (break-away design; one hand, a few seconds).
3. Power off: disconnect the power bank.
4. Record: time, reason, observations.
5. Report to the owner before any further session.

The rehearsal and its timing are evidence for S11.5.

## 8. Order of events (unchanged from M10, now with S11)

1. Bench gates pass on the exact configuration.
2. V0–V9.
3. Reviewer review with S1–S11.
4. Human-signed sign-off for the device_config_id.
5. Separate owner authorization.
6. Developer-only E1a body sessions.

Any configuration change creates a new device_config_id and voids the sign-off.
