# Engineering handoff — M5: real-data semantics, contact-v1 normal opposition, BHaM thumb axes, Phase-A tooling (2026-11-07)

Branch `m5-real-data-semantics`. GOS-Hand-1 unchanged (model 0.5.0, 20 finger DOFs). Ec not promoted. No hardware, no
wearable-inference models. Opposition revision 6. Many passing tests are evidence of software consistency, not of anatomical
accuracy.

## 1. RGB-HJK source-semantics correction (`docs/reports/m5-rgbhjk-semantics.md`)
- **Quantity.** The 3D included angle at each joint (publication §2.5). The originals are kept verbatim as
  `included_angle_3d_deg`, with explicit landmark triplets (wrist as the proximal landmark for MCP/CMC), validity masks,
  per-angle uncertainty (robust within-hold σ, median ≈ 1°) and mapping version `rgbhjk-mapping@2`. The model is compared
  only in this space, using included angles computed from GOS-Hand-1 FK landmarks.
- **IDs.** Table 5 says Trial_ID = trial index and Grasp_ID = grasp category. The files show the opposite roles:
  - Grasp_ID runs 1–25, five per Trial_ID, and the rest rows carry over the previous Grasp_ID (a running counter);
  - the five instances inside a Trial_ID are posture-identical (16°; position means equal within ~3°);
  - Trial_IDs differ strongly from each other (96°).

  Status `CONFLICT_RESOLVED_BY_DATA`, original IDs kept, author confirmation requested. **Grasp names** are not assigned:
  the block signatures do not confirm the description order.
- **Not inferred:** thumb CMC flex/abd decomposition, MCP abduction, DIP.
- **Leakage audit:** 0 frames shared between train and test, 0 instances spanning blocks, 0 duplicate vectors.

## 2. Before/after of the M4 real-data results (`docs/reports/m5-rgbhjk.md`)
M4 outputs are kept unchanged as `*_M4_PRE_SEMANTIC_AUDIT`.

| metric | M4 | M5 | why |
|---|---|---|---|
| Index MCP "beyond 3σ" | 7.0 % (fit residual with UI-bound penalty) | 6.4 % of frames above the model's abduction-0 maximum + 3σ | now a geometric reachability statement |
| index MCP "at visualization bound" | 16 % | 0 % below the UI lower bound (diagnostic only) | UI bounds no longer act as constraints |
| planar joints residual | ≈0 | 1.5e-11° | identity (180° − \|q\|), not validation |
| thumb CMC identifiable | 0–1 % | not decomposed | one scalar, two DOF |
| LOSO template RMSE | 11.40° | 11.40° (8.96–18.70) | grouping was already data-driven |
| held-out repetitions | 10.32° | 10.32° | no leakage found |
| LOSO, paper-literal grouping | — | 21.73° | mixing grasps: consistent with the ID conflict |

## 3. MCP discrepancy investigation (observation space)
- With MCP abduction 0, the model's MCP included angle is **largest at q = 0**. Flexion and extension both lower it, so
  the flexion sign is not observable and no extension can explain high observed values.
- Observed values above the model maximum: index 12.6 %, ring 6.1 %, little 4.9 %, middle 2.1 % of frames. They require
  the finger to lie closer to the wrist→MCP line than the model's neutral splay (about 11° for the index).
- With abduction free over ±30°, only 0.6–1.3 % remain unreachable (≈180°, consistent with estimator artefacts).
- Strongly subject-dependent (index 3.6–26 %) and block-dependent (block 3: 33 %).
- **Classification:** model neutral configuration / splay geometry plus unobserved abduction, with a small tracking-artefact
  tail. Not a definition or conversion error (both sides now use identical definitions); not a physical range limit.
  Nothing was changed (per directive).

## 4. Contact-v1 angle specification and tests (`docs/opposition-spec.md` §10)
- **Metric.** `contact-v1/normal-opposition@1` = acos(clamp(−n_thumb·n_target)) with outward normals at the modelled
  contact points:
  - exact capsule contact points when both lie on their patches;
  - otherwise the nearest allowed-patch points, by alternating exact projection (side: radial normal; cap: (p − B)/r),
    labelled "potential compatibility, not proof of contact".
- **Thresholds.** 30/45/40° are provisional placeholders for this metric only.
- **Inherent property.** With exact on-patch capsule contact the error is 0 by construction; the metric discriminates only
  off-patch configurations.
- **Versioning.** The revision-5 metric `patch-centre-offset@1` is kept as a diagnostic; the M4 migration tool is pinned
  to it and reproduces the stored values (34/34).
- **Tests.** 5 new Python tests (including a dense exact search and cap normals); 41 browser parity cases (29 off-patch).

## 5. BHaM functional thumb-axis report (`docs/reports/m5-bham-thumb.md`; participant B002, R1)

**Data and quality**
- **Hand.** B002's recorded hand is the left hand, converted by explicit reflection.
- **Markers.** All thumb-cluster, palm and wrist markers are present in every frame. The filtered data are the originals
  rotated 180° (0.5 mm RMS after alignment).
- **Rigid-fit RMS** (soft-tissue proxy): 0.3–2.5 mm median by segment.
- **Dropout.** A 3-marker cluster loses its pose with one missing marker. Simulated dropout leaves 62 % of Prox frames valid
  but changes the axes by only 0.1–0.25°.

**Functional axes and centres**
- **Centres** (SCoRE): residual 1.7–1.8 mm. Functional lengths: metacarpal 44.2 mm, proximal phalanx 34.4 mm
  (legacy model: 36/27 mm).
- **MCP:** single-axis fraction 0.96, off-axis 4.0°, **inclined 18°** to the proximal bone axis.
- **IP:** single-axis fraction 0.95, inclined 11°.
- **MCP–IP axes 12.7° apart.** The legacy model assumes parallel hinges with no inclination.

**CMC**
- **Coupling.** Coupled axial rotation fitted in rotation space: **k = 1.52** (FreeK 1.47). k = 0 → 2.31° train /
  3.83° held-out-task error; k free → 1.16° / 0.93°.
- **Calibration of the metric.** The descriptive swing-twist slope (1.19) is not k: the same metric gives 0.95 for Bc with
  k = 0, because of gimbal geometry.

**Model comparison** (rotation space, the same observations for all models)

| model | held-out trials MCP / IP | held-out task | parameters |
|---|---|---|---|
| C (legacy: parallel, perpendicular) | 8.15 / 8.82° | 8.64° | 7 |
| Beff | 4.47 / 6.50° | 6.49° | 10 |
| Eeff | 2.51 / 6.50° | 5.67° | 12, plus 1 extra DOF per frame |

- Beff axis stability across leave-one-trial-out: ≤ 1.1°.
- IP-centre residual: 3.1 mm (C), 1.6 mm (Beff), 1.0 mm (Eeff).
- **Failure cases:** the IP axis is task-dependent (up to 44–89° in low-range tasks); Eeff does not improve IP.

**IK screening**
- IK `mp_flexion` tracks the marker-derived MCP angle (r = 0.99), with a smaller range (66° vs 77°).
- IK artefacts flagged: cmc −131° in RoM_Ind_ABAD; IP jumps in RoM_Th_FE.

**Interpretation.** On one participant, both the parallel-perpendicular hinge structure and k = 0 are clearly disfavoured
on held-out data. No promotion follows: this is a single participant.

## 6. Parameter and uncertainty comparisons
Reported per variable with its evidence source:
- **Marker positions:** observed.
- **Poses:** derived.
- **Axes and centres:** fitted, with leave-one-trial-out spread and SCoRE condition number.
- **k:** fitted. The naive Gauss–Newton std (0.02) is optimistic because frames are autocorrelated.
- **IK angles:** derived by another model, screened only.

Zero-angle gauges explain the hinge models' rank deficiency. Measurement uncertainty is not documented by the dataset.

## 7. Phase-A recording report (`docs/reports/m5-phase-a.md`)
**Not recorded.** Practical blocker: no camera in the cloud environment; the developer has to record.

Ready and verified:
- capture instructions;
- `tools/process_capture.py` (MediaPipe 1.2.2, pinned model hash);
- a runtime smoke test on a blank video (15 frames, 0 detections);
- synthetic conversion tests: invalid frames kept, palm frame invariant to camera pose, left hand by reflection;
- single-camera R1 labelling with a `not_observed` list.

## 8. Actual CI status
See the PR checks for `m5-real-data-semantics`, plus a clean-clone run (reported in the chat reply).

## 9. Remaining questions for architectural decisions
1. Accept the data-driven resolution of the RGB-HJK Trial_ID/Grasp_ID conflict, or wait for author confirmation before
   citing block-level results?
2. MCP gap: should a later milestone test an adjusted neutral splay (rest directions) against held-out RGB-HJK and BHaM
   data, or keep the legacy geometry until R2 data exist?
3. BHaM: authorise a credential path for range-reading further participants (the token in this chat was not usable under
   this session's permissions), so that participant variation of axes and k can be measured.
4. Should new experimental thumb variants default to effective axes with inclination and non-parallel MCP/IP, plus
   CMC axial coupling, given one-participant evidence?
5. Phase A: the developer to record two sessions and upload them, or defer.

## 10. Next milestone (proposed)
M6: Phase-A recording and processing; BHaM thumb study across participants with an uncertainty model; decision on neutral
splay / effective-axis defaults; RGB-HJK author confirmation.
