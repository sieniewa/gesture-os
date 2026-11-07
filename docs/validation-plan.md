# Validation plan: reference contact poses and anatomical reference data (M2b, P1)

Status: **PLAN, no data collected.** No hand model, thumb variant or opposition check in this repository has been
validated against human data. This plan describes how that could be done without hardware selection or sensor models.

## 1. What must be validated
| Item | Question | Needed data |
|---|---|---|
| Geometry (GOS-Hand-1) | Segment lengths, MCP/CMC base positions, natural splay | Per-participant 3D landmark positions in a flat-hand reference pose |
| Thumb kinematics | Hinge axes (CMC oblique axes, MCP/IP), coupled pronation, which variant (B/E/other) reproduces measured motion | Thumb motion sequences (flexion, abduction, opposition circuits) with landmark trajectories |
| Joint ranges | Visualization vs anatomical bounds, thumb MCP/IP hyperextension | Active ROM per joint per participant (goniometer or motion capture) |
| Opposition | Contact geometry for pulp, tip and lateral pinch; pad orientation | Static pinch poses with known contact type, thumb and finger pad normals |
| Opposition checks | Whether curl, tilt, normal-mismatch and contact thresholds separate real from implausible pinches | Real pinch poses (positives) plus deliberately implausible synthetic poses (negatives) |

## 2. Reference contact-pose protocol (proposal)
- **Pinch set per participant:** pulp-to-pulp and tip-to-tip with each long finger (8 poses), lateral (key) pinch (1),
  each held about 3 s, 3 repetitions, both hands. Also flat hand, fist, and the Open/Spread presets for calibration.
- **Measurement options (no selection made):** optical marker motion capture (gold standard for landmarks), multi-view
  markerless pose estimation (MediaPipe-compatible 21 landmarks), and goniometry for static ROM. Each modality's own error
  must be characterised before it is used as ground truth.
- **Derived quantities:** participant segment lengths, landmark positions, inverse kinematics to GOS-Hand-1 joint angles
  (needs the IK tool, not yet implemented), pad normals from fitted fingertip surfaces, measured contact type.
- **Provenance:** recorded with `provenance.kind = "real"`, participant/session IDs, modality and calibration, in
  `gesture-os/pose-sequence@1` files; consent and data-protection requirements must be settled first (owner decision).

## 3. Use of public datasets (to be checked)
Public 3D hand-pose datasets could provide early landmark distributions. Before use, check for each: licence terms,
landmark definitions vs MediaPipe-21, whether contacts are annotated, and capture accuracy. None has been downloaded or
evaluated yet; dataset names are deliberately not listed until the licence and suitability review is done.

## 4. Analyses once data exist
1. Fit per-participant geometry; compare with legacy defaults (report errors, do not overwrite the legacy baseline).
2. IK-fit each thumb variant to the measured opposition poses; compare residuals (variant selection evidence).
3. Evaluate the opposition checks on real pinches (sensitivity) and on synthetic implausible poses (specificity); derive
   thresholds only from this evidence, with a held-out participant split.
4. Report with GOS-Bench-1 v1 conventions (participant-macro primary, pooled secondary).

## 4b. M3a proposal: validating realistic pinch poses against independently measured geometry
1. **Per-participant geometry first.** Measure segment lengths, MCP/CMC base positions and natural splay in a flat-hand pose;
   build participant-specific model instances (calibration override). Never reuse the legacy defaults for comparison.
2. **Reference pinch library.** For each participant and hand: pulp-to-pulp with each long finger (priority: index, middle),
   tip-to-tip (index, middle), lateral (index); 3 repetitions, 3 s holds; record the contact type by protocol.
3. **Model fitting, not optimisation-to-checks.** Fit Bc, Ec (and A) to the measured landmarks by IK (least-squares landmark
   error with joint bounds); compare residuals (mm), the joint values required (especially thumb MCP/IP extension and CMC
   coupling), collisions and pad-normal mismatch against measured pad orientations.
4. **Check calibration on real data.** Compute every opposition quantity on the measured poses and set candidate thresholds
   from their distribution (for example the 95th percentile) on a training split; report sensitivity and specificity on
   held-out participants against deliberately implausible synthetic poses.
5. **Decision rule (proposal, for approval).** A candidate becomes eligible for promotion only if its median IK residual on
   held-out reference pinches is lower than the baseline's without extreme extension, and it meets the §9 promotion criteria.

## 5. Decisions needed before data collection (owner / ChatGPT)
Participant number and diversity, modality choice for ground truth, consent and storage policy, which pinch types are
in scope for the product, and acceptance criteria for "anatomically plausible".
