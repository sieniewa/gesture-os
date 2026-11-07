# GOS-Hand-1 / GOS-Bench-1: Reference Architecture & Traceability

**Status:** Implemented software reference scaffold, not an approved wearable sensing architecture. 2026-11-07.

## Functional boundaries

```text
SOURCE DATA / SENSOR TRANSPORTS
  -> Source adapter (units, indexing, metadata, raw samples retained)
  -> Source synchronization (clock mapping + uncertainty; no hidden resampling)
  -> Calibration (frames, joint limits, fit, handedness, participant geometry)
  -> Pose estimator (separate algorithms per sensing family)
  -> GOS-Hand-1 canonical pose + per-component measurement provenance
  -> Kinematic FK consistency check / optional constrained refinement
  -> GOS-Bench evaluator (masked errors + split-specific generalization)
  -> Audit report (requirements, test version, caveats, failures, reproducibility)

                      [Gesture OS runtime]
  Validated pose -> gesture recognition -> intent gate -> command router
  -> safety/permission gate -> target controller -> truthful feedback
```

The reference package implements the **canonical pose**, **simplified FK**, **selected adapters**, **grouped splits**, **masked geometric metrics**, and **synthetic demo** only. Real-time inference, sensor synchronization with uncertainty, automatic calibration, model training, command routing and full fault handling remain unimplemented.

## Canonical kinematics

- `q[0:4]`: thumb CMC abduction, CMC flexion, MCP flexion, IP flexion.
- `q[4:8]`: index MCP flexion, MCP abduction, PIP flexion, DIP flexion.
- `q[8:12]`: middle, same order.
- `q[12:16]`: ring, same order.
- `q[16:20]`: little, same order.
- `wrist_q[0:2]`: wrist flexion, deviation.
- FK outputs landmark ordering 0 (wrist), 1–4 (thumb), 5–8 (index), 9–12 (middle), 13–16 (ring), 17–20 (little).
- +flexion bends toward palmar negative z.
- `T_wrist_from_palm` includes wrist rotation and a person-specific wrist-to-palm offset.
- Left geometry is a **parity mapping** before rigid transforms, not a rotation and not necessarily raw phone-camera coordinates.
- A real anatomical hand model must establish calibrated joint-axis definitions, thumb twist, palm arch, and bone lengths before publication-grade scoring. The current 20-DOF model is a **minimum research representation**, not exact anatomy.
- Ring-to-finger attachment requires its own calibrated transform; ring measurements cannot be substituted for fingertip positions.

## Source adapter contracts

A fully certified adapter must provide:

1. Source artifact URI, version, license and checksum.
2. Raw sample rate, timestamps, channel definitions, units, labels and participant/session identifiers.
3. A tested time conversion into `timestamp_ns`, with alignment uncertainty.
4. Explicit frame transform from source coordinates to a named wrist/palm frame.
5. Mapping from source joint definitions to GOS 20-DOF and 21-landmark identifiers, with **unmapped angles invalid**.
6. Ground-truth method, reference measurement limitations and quality masks.
7. Group-disjoint test split metadata (user/session/activity).
8. Conversion tests (unit scale, axis direction, sign, time alignment, landmark order).

**No automatic cross-dataset comparison** should be run until these conditions are met. Published MPJPE values use different reference measurements and task distributions.

## Dataset integration status

| Research source | Implemented now | Not yet implemented / verified |
|---|---|---|
| GOS canonical NPZ | Read/write 21x3 and 20-angle samples with validity masks | Multi-device samples and per-landmark provenance |
| emg2pose | Official metadata CSV index and split labels | HDF5 samples, correct UmeTrack-to-GOS angles, anatomical calibration |
| WatchHand | Load processed echo-profile NPY and GT-time → echo-index mapping | Pose label extraction, alignment QA, source-frame registration |
| MediaPipe world landmarks | Rebase 21 metric points to wrist origin; retain source axes | Certified anatomical frame alignment / angle extraction |
| EITPose | Manifest with explicit conversion blocker | Source-specific label and feature converter |
| Ultrasound | Manifest with explicit conversion blocker | Source-specific converter; validate data access/license |
| Optical wrist tracking | Manifest with explicit conversion blocker | Source-specific calibration and privacy controls |

## Benchmark protocol and acceptance

The fundamental rule is **report an error only where valid paired reference and predictions exist**. Report coverage separately so missing difficult frames cannot artificially improve accuracy.

- MPJPE: arithmetic mean of the Euclidean distance (mm) on valid corresponding landmarks. Always include `n` and coverage.
- Fingertip error: arithmetic mean of Euclidean distances (mm) on valid corresponding indices [4,8,12,16,20]; include per-finger results.
- Joint MAE: mean absolute angle deviation (degrees) on comparable valid DOF indices.
- Report medians, 95th percentiles, confidence intervals (future), latency distributions (future) and failure rates.
- Frame comparisons must match **after registration**. Never treat re-anchoring to wrist origin as a complete orientation correction.
- Time comparisons require a documented alignment method and uncertainty; reference SDK currently requires exactly equal nanosecond timestamps.
- Distinguish pose accuracy from gesture **intent** reliability; accuracy does not independently demonstrate ≤1 accidental action / 8h.
- `SYNTHETIC_FK_ONLY` demo data is entirely manufactured from the same FK model. It validates numerical behavior, NOT sensor observability.

### Proposed real-data benchmark order

1. B01: Single-finger isolated flexion and splay, including difficult PIP/DIP and thumb motions.
2. B02: Compound and thumb-opposition configurations; report ambiguous/unobservable cases.
3. B03: Dynamic motion sequences and relative ring paths.
4. B04: Object interaction with reference ground-truth limits documented.
5. B05: Sleeve, walking, re-wearing, different sessions and users.
6. B06: Negative-use tests, false-action measurement, failure response.

## Leakage-resistant splits

- **cross-user**: group by participant ID (no participant in both train and test).
- **cross-session**: group by participant+session ID (do not split windows of the same session).
- **unseen activity**: group by activity ID and reserve entire activities.
- **cross-day**: reserve later-day sessions. Random frame splits are not valid evidence of cross-day generalization.
- **nested validation**: reserve a separate validation group for model selection, so the reported final test isn't repeatedly optimized.

`group_split` implements the basic group-exclusion primitive. It does not yet implement stratified group CV, nested validation or confidence-interval estimation.

## Status tracking

Approved requirement identifiers and targets are **not modified** by this software scaffold. See `requirements_traceability.csv` for the major trace links. Implemented numerical self-tests do not mark product requirements as passed.
