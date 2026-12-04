# M10 independent electrical-safety review: reviewer requirements and checklist

> **This is preparation material, not certification.** No reviewer has been named or contacted. AI-generated documentation is
> not certification. IEC 60601-1 may inform the review; checking selected leakage-current numbers is **not** a compliance claim.
> No body-contact testing happens without (1) a signed review by a qualified, independent human reviewer covering the exact
> configuration and (2) a separate body-contact authorization from the project owner.

Machine-readable checklist: `research/m10/safety_checklist.json` (22 items in the 10 areas below). The software wear gate
`gesture_os/sensing/safety_gate.wear_permitted` and the recorder refuse `contact="body"` sessions unless every item is
`pass` (or `not_applicable` with a justification) in a human-signed sign-off whose scope matches the device configuration id,
the sign-off is unexpired, and the owner's authorization reference is present. The template ships unsigned (`signed_by_human: false`).

## 1. Who can review (requirements, no identity invented)

1. Qualified biomedical, clinical or electrical instrumentation engineer with documented experience in the electrical safety of
   equipment connected to people.
2. Practical leakage/patient-auxiliary-current measurement with a calibrated electrical safety analyser implementing the IEC 60601-1
   measuring device (or an accredited test laboratory).
3. Independent of the design and the development work (not the developer; not an AI system).
4. Accountable in a professional role (institutional clinical engineering, university technical safety office, accredited test lab)
   and able to issue a signed written report with scope, conditions and expiry.
5. States the standards, classification assumptions and measurement conditions used, and the limits of the review.

Where to look: university biomedical/clinical engineering or technical safety office; hospital clinical engineering; accredited
electrical-safety test laboratories; a university EMG/biomechanics laboratory with its own equipment-safety procedure (this also
fits the preferred "university lab access" route, where the lab's own system and procedures may apply instead).

## 2. Review areas (M10 directive) and what we hand over

| area | covers | evidence package from us |
|---|---|---|
| S1 Isolation / mains | every conductive path; battery-only during wear; interlocks against chargers, HDMI, USB to mains PCs, bench instruments | block diagram with all ports, operating procedure, photos |
| S2 Normal + single-fault hazards | AFE/bias faults, supply faults, firmware faults, wrong cable, liquid | hazard table (FMEA-style), max current per electrode line |
| S3 Leakage + auxiliary currents | patient leakage and patient auxiliary current, AC and DC, NC and reviewer-chosen SFC, measured by the reviewer | rig in the exact configuration, phantom leads, operating modes list |
| S4 Reference/bias safety | DRL current limiting, saturation/lead-off behaviour, common reference across two ADC chips, lead-off excitation current | schematic (vendor), bench measurements on phantoms |
| S5 Electrode/cable failures | broken shield, exposed conductor, lead short, snag, dry-electrode edges, corrosion; break-away | fault-insertion records on phantom |
| S6 Battery/charging | cell type and protection, pass-through charging prohibited, **no charging while worn** | battery datasheets, procedure |
| S7 Temperature/skin | worst-case surface temperature, materials, cleaning, single-use rules, stop criteria | bench temperature log, material list |
| S8 Emergency removal/shutdown | one-handed removal in seconds, power-off without tools, software safe state | timed drill on a phantom forearm, dispatcher-disabled test output |
| S9 Instrumentation/procedures | bench instruments only in phantom sessions; verification sequence with hold points | `pre-wear-verification.md`, bench reports |
| S10 Standards/classification | standards used as informative references, applied-part assumption, gaps; exact scope and expiry | reviewer statement |

## 3. Configuration-specific notes for the preferred candidate (B1: PiEEG-16 + Raspberry Pi)

- The vendor states the board has **no isolation circuitry** and that galvanic isolation depends entirely on battery operation;
  no wall charger, no HDMI/USB/Ethernet to mains-powered equipment while electrodes are on a person; charge the power bank
  before, never during, a session (`docs.pieeg.com/hardware/devices/pieeg-16/safety/`). These become procedure items S1.2/S1.3/S6.2.
- Live viewing uses WiFi from the Pi to a laptop that is itself on battery (vendor-described configuration); no cables.
- Power banks with pass-through charging must not be used while worn (S6.1).
- The vendor states PiEEG-16 is not a medical device and not certified for use with the human body. The review decides whether
  and under which conditions developer-only E1a/E1b wear may proceed.

## 4. Sign-off record (template in the checklist JSON)

`reviewer {name, organisation, qualification, independence_statement}`, `signed_by_human`, `report_ref {file, sha256}`, `date`,
`valid_until`, `scope.device_config_id` (any hardware/firmware/power/cable/electrode/band change voids it), `conditions`,
per-item results, `body_contact_authorization {by, date, ref}` from the project owner.
