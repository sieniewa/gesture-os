# Long-term research program: five directions (M14)

**This is a research roadmap, not an authorization.** None of these directions starts as a workstream until its
dependencies exist and the owner approves it. Each experiment below runs only after the gates it names (H2 for anything on
a person).

**Naming:** the directive calls these R1–R5. In this repository R1–R4 are already the outreach requests and R0/R1/R2 are
evidence levels, so the directions are labelled **RD1–RD5** here (RD1 = directive R1, …, RD5 = directive R5).

| | direction | main hypothesis | needs |
|---|---|---|---|
| RD1 | Intentionality | deliberate commands can be separated from everyday movement well enough for ≤ 1 unintended action per 8 h, with acceptable intended success | G1 + H2 |
| RD2 | Persistent personalization | after re-wearing, ≤ 60 s quick recalibration restores ≥ 90 % accuracy | G1 + H2, multi-session data |
| RD3 | Motor information bandwidth | wrist sensing recovers more finger information than a handful of discrete gestures | G1 + calibrated reference (R2) |
| RD4 | Sensor fusion | a ring or alternative sensor adds enough information to justify its cost and complexity | RD3 baseline + second sensor |
| RD5 | Universal interaction | one semantic vocabulary works across applications without excessive relearning | G2 controller + 2 receivers |

## RD1: Intentionality

- **Hypothesis:** deliberate activation + rejection + bounded steps (C1) + default-deny keep unintended external actions at
  ≤ 1 per 8 h, while intended-command success stays ≥ 95 %.
- **Evidence so far (replay of public GRABMyo data, R1 at best):**
  - no tested system passes U1;
  - the best confirmed system is ≈ 30× over the governing rate;
  - re-donning collapses rejection (M11b, M12 stored evaluation).
  - C1 bounds the size and rate of an error but does not prevent it.
  - Large-scale wrist sEMG work (Kaifosh & Reardon, *Nature* 2025) shows generic gesture decoding is feasible with very
    large training data. It does not establish our false-activation rate.
- **Unresolved:**
  - false activations during real daily activity (no background exposure measured);
  - dependence of episodes within sessions;
  - the effect of the arm-raised posture.
- **Experiment:** the E1b shadow study under statistics revision 5. Three held-out unknown families, ≥ 299 armed episodes
  (more with clustering), registered unarmed background exposure (≥ 23.97 h for a zero-event bound at 0.125/h), measured
  episode frequency.
- **Success:**
  - U1 cluster-aware one-sided upper bound ≤ 1 % **and** intended-command success ≥ 95 %;
  - background bound consistent with ≤ 0.125/h at the measured frequency.
- **Failure:** the bound stays above 1 % at the registered sample, or intended success falls below 95 % when rejection is
  tightened.
- **Dependencies:** H1, H2, a registered plan.
- **Commercial relevance:** decisive. False activations are the most likely reason users abandon gesture input.

## RD2: Persistent personalization

- **Hypothesis:** a stored profile plus ≤ 60 s quick recalibration after re-donning restores ≥ 90 % accuracy (lower bound)
  for most users.
- **Evidence so far:** M10/M11b replay. Calibration of about 65 s is needed for the placeholder decoder (EXTENDED_CALIBRATION);
  P2 is not demonstrated; replay electrodes are not re-placed by real users.
- **Unresolved:**
  - electrode-shift tolerance on our layout;
  - skin and sweat changes over a day;
  - how many users fall below target.
- **Experiment:** multi-day re-donning sessions (P2 population-pooled, participant-aware CI, full per-participant report),
  then participant-specific acceptance.
- **Success:** participant-aware pooled lower bound ≥ 90 % with ≤ 60 s recalibration, and the share of below-target
  participants reported and acceptable to the owner.
- **Failure:** the lower bound stays < 90 %, or more than 60 s is needed.
- **Dependencies:** H2, profile persistence (ADR-001 P1).
- **Commercial relevance:** daily re-calibration cost decides whether people keep wearing it.

## RD3: Motor information bandwidth

- **Hypothesis:** wrist sEMG (optionally + IMU) can estimate more than discrete classes: continuous finger flexion for at
  least the thumb and index, at an accuracy useful for control.
- **Evidence so far:**
  - M8 evidence registry and GRABMyo baselines (discrete classes only);
  - GOS-Hand-1 and its evaluation tools ready;
  - thumb axes uncalibrated;
  - abduction-resolving reference data missing (M7).
  - Published large-scale results report continuous outputs (e.g. handwriting) with population-scale data. Our scale is
    not comparable.
- **Unresolved:**
  - which DOFs are observable from our electrode layout;
  - reference-truth quality (R2 needed);
  - per-user vs generic models.
- **Experiment:** synchronized wrist recordings + calibrated hand reference (multi-view or markers). Per-DOF error against
  GOS-Bench-1 targets, with identifiability reported.
- **Success / failure:** per-DOF errors meet pre-registered thresholds for named DOFs at R2 / they do not.
- **Dependencies:** G1 + H2; a calibrated reference rig (cost not yet estimated); M7 reference-data items.
- **Commercial relevance:** separates a "gesture remote" from an "input platform". A long-term differentiator, not needed
  for V1.

## RD4: Sensor fusion (wristband + ring or alternative sensing)

- **Hypothesis:** a ring (or acoustic, ultrasound or other sensing) adds information that wrist sEMG cannot provide
  (e.g. fingertip contact, thumb–index pinch state) enough to justify the extra device.
- **Evidence so far:** M8 ring-observability analysis (model-based); ring placement UNDECIDED; no ring hardware.
- **Unresolved:** real information gain, user acceptance of a second device, synchronization between devices.
- **Experiment:** the same task with and without the second sensor; pre-registered metric (accuracy, false activations or
  bandwidth); synchronized recording (`sync.py` principles).
- **Success:** a pre-registered gain at R2 that exceeds a cost/complexity threshold set by the owner.
- **Failure:** no significant gain, or the gain is only in conditions irrelevant to the target workflows.
- **Dependencies:** RD3 baseline; a second sensor; G1-level verification of that sensor.
- **Commercial relevance:** affects BOM, comfort and positioning (single wristband vs kit).

## RD5: Universal interaction

- **Hypothesis:** a small semantic vocabulary (activate, select, navigate, adjust, confirm, cancel) learned once transfers
  to a second application with little relearning.
- **Evidence so far:** none for Gesture OS. The C1 allowlist and dispatcher exist. Semantic layer gap S1 (ADR-001).
- **Unresolved:**
  - whether semantic operations map naturally onto different apps;
  - discoverability;
  - conflicts with app shortcuts.
- **Experiment:** Workflow C (`product-experiments.md`). Learn in app 1, measure time-to-proficiency and errors in app 2 vs
  a control.
- **Success:** the pre-registered relearning criterion is met (e.g. app-2 proficiency within a stated number of trials).
- **Failure:** transfer is no better than learning a new mapping.
- **Dependencies:** a G2 controller; two receivers; S1/S2.
- **Commercial relevance:** the core of the platform and developer-ecosystem thesis.

## What may proceed before hardware (low cost, no new large simulation)

- M7 Phase-A video capture by the developer (camera only, R1). It supports RD3 reference preparation.
- Registration of the revision-5 observation plan for RD1/RD2 (owner action).
- Workflow pilots **without sensing** (keyboard or Wizard-of-Oz) to test whether the V1 actions are worth automating at
  all (`product-experiments.md` §4).
