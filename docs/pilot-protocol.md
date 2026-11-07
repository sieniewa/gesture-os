# Pilot reference-data collection protocol (draft, M3b)

**Status: DRAFT for owner review. No data has been collected. No hardware has been selected or purchased.**
Purpose: obtain independently measured, calibrated hand poses (evidence level **R2**) and real videos/estimates (**R1**) to fit
and test the hand model (`gesture_os/fitting.py`) and the contact definitions (`spec/contact_surfaces.json`).
Data format: `gesture-os/reference-session@1` (`gesture_os/reference_schema.py`, example in `docs/examples/`).

## 1. Ethics, consent and data protection (must be resolved BEFORE any collection)
- **Ethics review:** identify the applicable institutional ethics committee / IRB (or equivalent for a company setting) and
  obtain its decision. Hand-motion recording of adults is usually low-risk, but video may capture identifying features.
  Owner decision required.
- **Data protection:** hand images and motion can be personal data (e.g. under GDPR). Determine the legal basis, controller,
  storage location and retention period; complete a data-protection impact assessment if required.
- **Consent (plain language), covering:** purpose; what is recorded (hand video/markers, measurements, no face); storage and
  retention; who can access it; whether de-identified data may be shared; that participation is voluntary.
- **Withdrawal:** participants may withdraw at any time without giving a reason. On withdrawal, their records are deleted
  (consent.status = withdrawn; trials removed; the validator rejects stored trials without granted consent). Results already
  aggregated and published may not be fully reversible; say so in the consent form.
- **Data minimisation:** pseudonymous participant codes only (key file stored separately and access-restricted); no names,
  contact details, birth dates or face images in data files; age band and dominant hand only if needed for analysis.
- **Risk:** avoid forced end-range movements. "Maximal" trials mean comfortable active maximum; stop on discomfort. Exclude
  people with current hand injury or pain.

## 2. Participants and sessions (pilot)
- Pilot size: 4–6 adults (owner to confirm), both hands, 2 sessions on different days (cross-session repeatability).
- Session length: ≤ 45 min including calibration.

## 3. Measurements per participant
1. **Geometry (R2):** segment lengths of all phalanges and metacarpals by caliper (record uncertainty, e.g. ±1 mm), palm
   width/length, MCP/CMC landmark positions from a calibrated flat-hand capture.
2. **Calibration poses:** flat hand (palm down, fingers together), relaxed (hand hanging), fist.

## 4. Task list (each: 3 repetitions, 3 s hold, both hands; effort comfortable, then maximal where marked)
| Block | Tasks | Notes |
|---|---|---|
| A. Neutral | neutral (flat), relaxed | baseline geometry and resting posture |
| B. Individual fingers | flexion/extension of each finger (MCP, PIP/DIP), spread/close | comfortable + maximal |
| C. Thumb | radial abduction, palmar abduction, flexion across the palm, circumduction | comfortable + maximal |
| D. Opposition | thumb to index, middle, ring, little (tip of thumb to pad) | key data for the thumb model |
| E. Pinches | pulp-to-pulp and tip-to-tip with index and middle (priority), ring and little (advanced); lateral (key) pinch on the index | contact type fixed by instruction; record observed contact region and confidence |
| F. Repeatability | repeat D and E (index, middle) at session end and in session 2 | within/between-session variation |

## 5. Reference sources (choose later; no purchase authorised)
| Option | Evidence level | Observes | Limitations |
|---|---|---|---|
| Optical marker motion capture | R2 (after calibration) | landmark/marker positions, accuracy sub-mm to mm | skin-marker motion; thumb CMC hard to mark |
| Multi-view calibrated cameras + markerless estimator | R1–R2 (depends on validation) | 21 landmarks | estimator bias; occlusion in pinches |
| Single camera markerless (e.g. 21 landmarks) | R1 only | 2D/3D estimates | cannot resolve thumb axial rotation or pad orientation |
| Goniometer / caliper | R2 for static angles and lengths | individual joint angles, lengths | static only |
| Contact observation | per frame: observed (video close-up), protocol instruction, self-report | contact region | not a pressure measurement |

## 6. Analysis plan (links to tools)
1. Validate files with `reference_schema.validate`.
2. Fit participant geometry on training trials, evaluate held-out trials (`fit_train_test`), for A, Bc and Ec.
3. Report: held-out landmark error, fingertip error, contact-patch localisation (where contact is observed), joint-limit
   dependency, identifiable parameters (`docs/reports/m3b-identifiability.md`), left/right and between-session differences.
4. No promotion of any variant without held-out R2 evidence (`docs/candidate-model-Ec.md`).

## 7. Open decisions for the owner / ChatGPT
Ethics route and responsible institution; participant number; reference modality; storage location and retention; whether
de-identified data may be shared; which public datasets may be used for R1 (licences in `docs/reference-datasets.md`).
