# M10 pre-wear electrical verification plan

Sequence with **hold points (H)**. Nothing in this plan involves human skin until H5 has passed and the owner has given separate
body-contact authorization. Verification starts with test signals and electrical phantoms.

**Instrument rule.** Mains-powered bench instruments (signal generator, oscilloscope, PC with USB) may be connected **only in
phantom sessions with no person attached**, and are disconnected and removed before any wear. Unreviewed body-contact circuits are
never connected to ordinary mains-referenced instruments while worn. Preferred: battery-powered signal source and the rig's own
battery supply in every stage, so the tested configuration equals the worn configuration.

| stage | what | how | pass criterion (proposed; reviewer may change) | hold |
|---|---|---|---|---|
| V0 Documentation | collect vendor docs, schematics, battery datasheets, firmware/software versions; assign `device_config_id` | desk review | complete inventory (S1.1) | – |
| V1 Power-off inspection | cables, snaps, connectors, strain relief, sharp edges, enclosure | visual + continuity | no exposed conductors; break-away works (S5.2) | H1 |
| V2 Battery functional, inputs shorted | noise floor and offsets with all inputs tied to REF | E1a bench T1 (`e1a-bench-protocol.md`) | noise within vendor spec ±50 %; no saturation | – |
| V3 Test signals | sine/chirp/square via a 1000:1 attenuator (mV-level) into each channel; common-mode test | bench T2–T6 | rate, gain, frequency response, crosstalk, CMRR, sequence continuity per bench gates | H2 |
| V4 Electrical phantoms | resistive and RC electrode–skin models (e.g. 10 kΩ ‖ 47 nF and 200 kΩ ‖ 4.7 nF per electrode, dry-like), saline/agar tank with the band | bench T7–T8 | lead-off detection, noise with realistic source impedance, bias behaviour, no drops over ≥ 30 min | H3 |
| V5 Faults on phantom | lead off, REF off, BIAS off, lead-to-lead short, electrode-to-bias short, battery low, cable snag | bench T9 | safe, detected, logged; software safe state (dispatcher disabled) | – |
| V6 Thermal | worst-case run (2 kHz × 16 ch, max duration, warm ambient), surface temperature of body-worn parts | thermocouple/IR log (bench T10) | reviewer-defined limit (S7.1) | – |
| V7 Isolation and leakage | patient leakage and patient auxiliary current, NC and reviewer-chosen SFC, AC and DC, in the exact worn configuration (including the laptop/WiFi path) | **by the reviewer** with a calibrated safety analyser | reviewer-defined limits with stated classification assumption (S3) | H4 |
| V8 Emergency drill | one-handed removal and power-off on a phantom forearm | timed drill | within reviewer-defined time (S8.1) | – |
| V9 Sign-off | reviewer report signed; checklist items passed; owner body-contact authorization | `safety_gate.wear_permitted` returns True for the config id | all items pass | H5 |

After H5 (only with separate authorization): developer-only E1a/E1b wear under the reviewer's conditions. Any change to hardware,
firmware, power source, cables, electrodes or band creates a new `device_config_id` and returns to the affected stages.

Records: every stage writes an `emg-session@2` directory (`contact="phantom"`) or a bench report outside the repository; summaries
(no personal data) go into `research/m10/bench_reports/` once hardware exists.
