# M8: Sensing architecture feasibility (research report, 2026-11-24)

Status: **research assessment; nothing is selected or purchased.** GOS-Hand-1 (model 0.5.0) and M7 are untouched.
Requirements I01–I08, NF01–NF18, SR01–SR12, GOS-Hand-1 and GOS-Bench-1 are preserved by ID; their acceptance text is not
in this repository and is not restated.

Companion files:
- `research/m8/evidence.json` — every source, with verification level, licence and protocol, and each claim tagged measured / paper claim / estimate / hypothesis.
- `research/m8/assessment.json` — scores with ranges, the observability matrix and the weight profiles.
- `docs/reports/m8-sensing-matrices.md` — generated matrices and sensitivity analysis.
- `docs/reports/m8-grabmyo-baseline.md` — measured cross-day and cross-user sEMG baseline.
- `docs/reports/m8-ring-observability.md` — model analysis of what a ring can identify.

**Rules applied.**
- (1) Numbers from different papers are never ranked as if they came from one benchmark. The studies use different ground
  truth (motion capture, data gloves, MediaPipe estimates, Leap Motion), joint sets, metrics and protocols.
- (2) Every statement is a measured fact (of the cited study), a paper claim, an engineering estimate, or a hypothesis.
- (3) Verification level is recorded per source:
  - full text read in this session;
  - abstract or excerpt only;
  - secondary reporting only;
  - measured here.
- (4) The V1 gesture controller (6–8 deliberate gestures + one continuous control) and the Full hand-tracking system are
  assessed separately.

## 1. Evidence comparison by technology

### 1.1 Surface EMG (wrist band)
- **Physically observes.** Electrical activity of forearm muscles passing the wrist: mostly extrinsic flexors/extensors and
  their tendons' muscles, at the skin surface.
- **Inferred, not measured.** Joint angles, fingertip positions, gesture labels. Intrinsic hand muscles (interossei,
  lumbricals) are not under a wrist band, so MCP abduction and intrinsic-dominated motions are weakly coupled to the signal
  (engineering estimate, anatomical).
- **Demonstrated.**
  - emg2pose (193 users, 370 h, 16 ch at 2 kHz, mocap labels), measured: held-out-user joint-angle regression 12.2° /
    15.8 mm, held-out user+stage 15.8° / 21.6 mm. Tracking with a known initial pose: 7.7°.
  - The authors state static pose is only partially observable; the best model integrates predicted velocities.
  - Kaifosh et al. 2025 (Nature), measured, closed loop without per-user calibration: 0.88 discrete-gesture detections/s,
    0.66 target acquisitions/s, 20.9 wpm handwriting. Trained on 162–6,627 participants depending on the task.
    Personalisation +16% (handwriting). Full text was not readable here (HTTP 403); numbers come from the abstract and the
    released README.
- **Within / cross-session / cross-user (measured here, GRABMyo, 10 participants, classical pipeline, 12 wrist channels, 8
  gestures).**

  | condition | accuracy |
  |---|---|
  | within-day | 93.8 % |
  | another day after re-donning | 74.4 % |
  | another day + one recalibration trial per gesture | 88.8 % |
  | new user | 63.0 % |

  With 6 channels (one ring of electrodes) the numbers are 92.4 / 73.8 / 83.0 / 57.3 %.
- **Latency / sampling.** 2 kHz research bands; closed-loop control demonstrated. Window-based classical decoders add
  ~100–200 ms (estimate).
- **Power / size.** Band form factor demonstrated with dry electrodes. Power was not verified in M8 (estimate: tens of mW).
- **Interference.** Skin impedance, sweat, electrode shift, motion artefacts, arm posture. Sleeves are not an issue, but skin
  contact is required.
- **Calibration / re-wearing.** The dominant issue at small data scale (≈20-point drop, mostly recovered by ~1 trial per
  gesture). Large generic models reduce it (paper claim at thousands of users).
- **Data.**
  - emg2pose, emg2qwerty and the Kaifosh release are **non-commercial** (CC BY-NC-SA / CC BY-NC).
  - GRABMyo (CC BY 4.0 / ODC-By) and Hyser (ODC-By 1.0) are commercially usable with attribution.
  - Ninapro states no licence.
- **6–8 gestures:** yes (strongest evidence of all families).
- **20-DOF:** not physically identifiable from wrist signals alone (coupled extrinsic tendons, intrinsics unobserved);
  continuous estimates are model- and prior-driven.
- **Main uncertainty:** whether a small team, without thousands of users, can reach usable cross-day reliability with
  short recalibration.
- **Fastest experiment:** E1 (below). Its hardware-free precursor is already done (GRABMyo baseline).

### 1.2 Acoustic sensing (active sonar band; passive bio-acoustics)
- **Physically observes.**
  - Active: ultrasonic/near-ultrasonic echoes (18–24.5 kHz FMCW) from the hand's surface geometry, measured with speakers
    and microphones on the band. No skin contact is required.
  - Passive: body-borne vibrations (e.g. a 4 kHz accelerometer, ViBand) from taps and contacts.
- **Inferred.** Joint positions from echo profiles (learned mapping). Contact events (passive).
- **Demonstrated** (EchoWrist, CHI 2024, 12 participants per study, ground truth = **MediaPipe estimates**, i.e. R1-quality
  labels):
  - 20 joints at 4.81 mm MJEDE after 36 min of per-user data;
  - 12.2 mm user-independent;
  - 6.92 mm after ~1 min of user data;
  - wrist rotation 6.95°;
  - re-mounting between sessions included;
  - power 57.9 mW with BLE.

  Ring-a-Pose (ring version): 14.1 mm user-independent, 10.3 mm user-dependent; 7 micro-gestures 90.6 % / 99.3 %; 148 mW.
- **Interference** (paper claims). Sleeves block the signal. Holding objects and intense movement were untested for pose.
  Tested noise (61–72 dB(A)) had limited effect.
- **Data.** No public raw datasets identified.
- **6–8 gestures:** plausible. Hand-object interactions 97.6 %; a discrete vocabulary across days has not been shown.
- **20-DOF:** surface geometry carries more static-pose information than sEMG (paper claim + physics). Occluded and
  self-occluded fingers limit it; evidence is against estimator labels only.
- **Main uncertainty:** accuracy against a calibrated reference (mocap or glove), not MediaPipe; robustness to sleeves and
  grasping.
- **Fastest experiment:** E2.

### 1.3 Electrical impedance tomography (EIT)
- **Physically observes.** Trans-impedance between electrode pairs around the wrist: the conductivity distribution of the
  cross-section (muscle/tendon arrangement, which changes with posture).
- **Inferred.** Gesture class; wrist angles.
- **Demonstrated** (all classification, except wrist regression):
  - Tomo (UIST 2015): 97 % gross gestures, 87 % thumb-to-finger pinches at the wrist (abstract).
  - UCL 16-electrode wristband: 8 gestures at 97.9 % (abstract).
  - Zheng 2021: 3 WRIST DOF regression, RMSE 7.62°, 12 subjects (abstract).
  - **No finger-joint regression found.**
- **Interference.** Electrode contact, band tension, sweat. A patent covers the wearable EIT gesture concept (US11589814B2).
- **Data.** None public identified.
- **6–8 gestures:** demonstrated within session. Cross-session evidence was not found.
- **20-DOF:** not supported by evidence; the low electrode count limits spatial resolution (estimate).
- **Main uncertainty:** cross-session stability.
- **Fastest experiment:** only worth running if E1/E2 fail on static holds.

### 1.4 Ultrasound (A-mode or imaging)
- **Physically observes.** Acoustic reflections from internal tissue boundaries (muscle and tendon geometry and motion) under
  the transducers; it needs acoustic coupling.
- **Demonstrated.**
  - WULPUS A-mode, forearm, 4 channels, **2 subjects**, Manus glove ground truth, 23 DOF:
    - within-session R² 0.69 (MAE ~6°);
    - after armband repositioning R² 0.27–0.34 (MAE 9.5–11.2°);
    - fine-tuning −25 % MAE;
    - 33 mW, 29 ms on-device.
  - EMG + US fusion, **1 subject**: RMSE 10.6° vs 12.0° (EMG) vs 13.1° (US).
  - MIT wrist imaging (Nature Electronics 2026, 8 volunteers): 22 DOF claimed. Error metrics not verified here (press only).
  - EchoFlex: >98 % on 10 gestures.
- **Interference.** Probe placement and coupling (the largest measured repositioning sensitivity of any family here).
- **Data.** None public identified.
- **6–8 gestures:** yes within session.
- **20-DOF:** best physical access to deep tissue among wrist modalities (paper claim). Cross-session generalisation is the
  measured weakness.
- **Main uncertainty:** re-donning robustness with a wearable coupling method.
- **Fastest experiment:** defer; it is the most complex hardware.

### 1.5 Optical wrist sensing (cameras, thermal, IR)
- **Physically observes.** Images or silhouettes of the hand from the wrist (RGB, thermal 32×24 px), or IR transmission and
  reflection through the wrist (SensIR).
- **Demonstrated.**
  - FingerTrak: 20 joints, 6.46–8.06° angular error. Secondary reports only; tethered to a Raspberry Pi.
  - Back-Hand-Pose: 8.81° user-specific, 9.77° general model (Leap Motion ground truth). The fingers are scarcely visible
    from the wrist.
  - SensIR: 12 gestures, 93.3 %.
- **Interference.** Lighting, background, sleeves, occlusion by grasped objects; **privacy** (cameras on the body); power of
  image processing.
- **20-DOF:** direct geometric observation, but occlusion-limited. The general model generalised well (≈1° gap).
- **Main uncertainty:** an all-day power and form factor with line of sight.

### 1.6 Wrist + ring fusion
- **Physically observes.** Ring pose relative to the band (electromagnetic AuraRing: 5-DOF, 0.1 mm resolution, 4.4 mm
  dynamic accuracy, ring 2.3 mW; magnetic uTrack: 4.84 mm), or ring motion/orientation (IMU), or acoustic echoes (Ring-a-Pose).
- **Model analysis** (R0, `m8-ring-observability.md`). A 5-DOF ring on a proximal phalanx makes only the joints proximal to
  it identifiable:
  - index ring: index MCP flexion/abduction + wrist (4/22);
  - thumb ring: thumb CMC (2) + thumb MCP + wrist (5/22);
  - rings on all five fingers: 13/22.

  **PIP, DIP and thumb IP are never identifiable from proximal-phalanx rings.** Position-only or direction-only rings cannot
  separate wrist from MCP angles unless the wrist is observed separately.
- **Value.**
  - Geometric (user-independent physics) anchoring of exactly the joints wrist modalities observe worst: MCP abduction of
    the ringed finger, and thumb CMC for a thumb ring.
  - A direct thumb-to-index distance for opposition/pinch (two rings) and the wrist angles.
- **Fusion evidence:** none in the literature reviewed (hypothesis).

## 2. Observability assessment
Full matrix and basis per cell: `docs/reports/m8-sensing-matrices.md` §B.
- Demonstrated: individual finger flexion (sEMG, acoustic, optical, ultrasound within session), simultaneous fingers, and
  transitions.
- **Static holds** are a demonstrated weakness of sEMG (partial observability) and a strength of geometric modalities
  (acoustic, optical, ultrasound, EIT, rings).
- **MCP abduction** is nowhere separately demonstrated for wrist-only sensing (only plausible); a ring makes it geometric
  for the ringed finger.
- **Wrist orientation** relative to the forearm: demonstrated for EMG, acoustic, EIT and ultrasound. Relative to the world:
  a band IMU (standard; estimate).
- **World position:** not observable by any wrist modality without external or inertial dead-reckoning.

## 3. Datasets and licensing
| dataset | commercial use | content | M8 use |
|---|---|---|---|
| GRABMyo (PhysioNet) | **yes, with attribution** (CC BY 4.0 page / ODC-By readme) | 43 participants × 3 days, 12 wrist + 16 forearm ch, 16 gestures | used: cross-day/user baseline |
| Hyser (PhysioNet) | **yes, with attribution** (ODC-By 1.0) | 256-ch forearm HD-sEMG, 34 gestures, finger forces | candidate (finger-force regression) |
| emg2pose | **no** (CC BY-NC-SA 4.0) | 193 users, 370 h, wrist sEMG + mocap pose | research-only candidate |
| Kaifosh 2025 release | **no** (CC BY-NC 4.0) | 100 participants per task | research-only candidate |
| emg2qwerty | **no** (README NC / LICENSE NC-SA — discrepancy) | 108 users typing | not relevant |
| Ninapro DB1–10 | **unknown** (no licence stated) | incl. glove kinematics (DB8 glove on contralateral hand) | do not use for product work |
| putEMG | **no** (CC BY-NC 4.0) | 44 participants, 8 gestures | — |
| acoustic / EIT / ultrasound / wrist-optical | — | **no public raw datasets identified** | evidence gap |

All are registered in `spec/datasets.json`. Non-commercial sets may only be used in isolated academic research and never
feed product assets. The only kinematic-labelled wrist-sEMG data at scale (emg2pose) is non-commercial. A commercially
usable pose-labelled wrist dataset would have to be collected.

## 4. Feasibility scoring (D)
Scores are 0–5 with ranges, across 9 criteria, 10 architectures and 5 explicit weight profiles; Monte Carlo over the weights
and the score ranges. Tables: `m8-sensing-matrices.md` §D.

| profile | leader (P rank 1) | runner-up (P rank 1) | note |
|---|---|---|---|
| V1_controller | sEMG band (0.68) | sEMG band + EM ring (0.27) | removing any single criterion keeps sEMG first |
| Full_tracking | sEMG band + EM ring (0.52) | sEMG band (0.43) | fusion's tracking score is a **hypothesis** |
| Research_first | sEMG band (0.97) | — | driven by data accessibility |
| Wearable_product | sEMG band (0.49) | acoustic band (0.26) | acoustic leads if gesture or generalisation is de-weighted |
| uniformly random weights | sEMG band (0.67) | acoustic band (0.30) | no other architecture ever ranks first |

**Bias warning.** sEMG has by far the deepest evidence, so its scores carry fewer hypotheses; under-studied modalities
(EIT, acoustic) may be under-scored for lack of evidence rather than physics.

## 5. Main feasibility blockers
1. No commercially usable, pose-labelled wrist dataset exists. Full-tracking claims rest on non-commercial data (emg2pose) or
   on estimator labels (MediaPipe).
2. Re-wearing sensitivity is measured and large for sEMG at small scale (−20 points) and ultrasound (R² 0.69 → ~0.3);
   generic cross-user models need data at a scale the project does not have.
3. Static-hold observability is weak for sEMG, the strongest V1 candidate. V1 gestures should rely on dynamics/onsets, or a
   geometric modality must complement it.
4. Wrist-only signals cannot identify all 20 DOF (intrinsics, coupled IP joints). Full tracking will always be
   prior/model-assisted.
5. Acoustic, EIT and ultrasound have no public data and few groups, so they can only be validated by building.

## 6. Shortlist (two architectures)
1. **First test: dry multichannel sEMG wristband + band IMU** — best evidence for a 6–8 gesture V1, mature data and
   literature, wearable form factor. Full-tracking path: add an EM ring later (Section 9).
2. **Credible alternative: active acoustic wristband** (non-contact, commodity parts, measured low power). It observes
   static shape geometrically and is the only other architecture that ranks first under some weightings.

## 7. Recommended first physical experiments (E) — equipment classes only, no parts
- **E0 (done, hardware-free):** GRABMyo cross-day/user baseline.
  - Next hardware-free steps: (a) a temporal/onset gesture detector on GRABMyo to measure false activations during rest;
    (b) research-only replication of emg2pose baselines in an isolated environment (non-commercial).
- **E1 — sEMG V1 gesture feasibility (top candidate).**
  - Equipment classes: an 8–16 channel dry-electrode wrist band research acquisition system (≥1 kHz, ≥12-bit); band IMU;
    event logging.
  - Protocol: 6–8 V1 gestures + rest + a background-activity block (typing, walking, grasping objects); ≥10 participants ×
    ≥3 sessions on different days, with re-donning; one short recalibration trial per gesture.
  - Measurements:
    - per-gesture recall;
    - false activations per hour during background activity;
    - detection latency;
    - cross-day accuracy with and without recalibration;
    - comfort.
  - Pass (proposed): ≥ 95 % recall within session, ≥ 90 % after a ≤ 60 s recalibration, and a false-activation rate
    compatible with the unintended-action requirement (I07 safety topic). The exact threshold comes from the approved text.
- **E2 — acoustic band (alternative).**
  - Equipment classes: speaker(s)/microphone(s) with a ≥ 48 kHz audio front-end on a band; a **calibrated reference** (mocap
    or instrumented glove), not only MediaPipe.
  - Protocol: same gesture set + static holds + sleeves on/off + holding objects.
  - Measure gesture recall, pose error vs the calibrated reference, and sensitivity to sleeves and grasping.
- **E3 — ring add-on (Full-path de-risking, after E1).**
  - Equipment classes: electromagnetic or magnetic ring tracking (transmitter ring + band coils/magnetometers) and/or an IMU
    ring; calibrated reference.
  - Measure ring pose accuracy relative to the band during hand motion, and the improvement of MCP abduction, thumb–index
    distance and static-hold estimates when fused with sEMG.
  - Pass: a measurable reduction of errors on the joints the ring anchors.

## 8. Rejection conditions for the preferred candidate (sEMG)
Reject or demote sEMG as the V1 modality if E1 shows any of the following:
- (a) cross-day recall stays < 85 % after a ≤ 60 s recalibration;
- (b) false activations during the background block cannot meet the unintended-action requirement at a usable recall;
- (c) dry-electrode signal quality fails for a substantial fraction of participants (e.g. > 20 %, to be set);
- (d) static-hold gestures that the vocabulary needs are not separable from rest.

## 9. Does a ring close the gaps?
Yes for specific gaps:
- MCP abduction and flexion of the ringed finger(s);
- thumb CMC and MCP (thumb ring);
- the wrist angles;
- a geometric thumb–index distance for pinch and opposition.

All of these are physics-based and user-independent. **No** for PIP, DIP and thumb IP (never identifiable from
proximal-phalanx rings), or for un-ringed fingers. Practical concerns:
- power for active rings: 148 mW acoustic vs 2.3 mW for an EM transmitter;
- sizing;
- a second device to charge and wear.

## 10. Evidence still needed before procurement
- E1 results (cross-day, false activations, latency) on ≥ 10 participants.
- A licence-clean data plan: our own pose-labelled recordings with a calibrated reference, under the pilot protocol and ethics review.
- Requirement thresholds from the approved texts (I01, I02, I07, NF battery and comfort items) to turn the proposed pass criteria into gates.
- For E2/E3: confirmation that a calibrated reference (mocap or glove) is accessible.

## 11. Proposed M9 decision gates
| gate | question | evidence | decision |
|---|---|---|---|
| G1 | Is sEMG V1 viable? | E1 pass criteria (§7) | proceed to a V1 prototype spec, or switch to E2 |
| G2 | Is a geometric modality needed for static holds? | E1 static-hold separability | add acoustic band / ring, or keep onset-based gestures |
| G3 | Does a ring measurably help? | E3 fusion vs sEMG alone on ring-anchored joints | ring in the Full roadmap, or not |
| G4 | Licence-clean data path | own recordings + GRABMyo/Hyser only for product work | approve the data collection plan |

## 12. Questions requiring architectural approval
See the M8 handoff.
