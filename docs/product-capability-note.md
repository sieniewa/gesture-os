# Engineering note: what the kinematic model is expected to support later (M7)

Status: research and architecture note. **No sensor is selected and no wearable inference model is trained.** It describes
what a validated hand model would enable, what each product capability needs from it, and where lower-dimensional
observable features would be enough. Requirement IDs are cited only by the topics communicated (`REQUIREMENTS.md`); their
acceptance criteria are not restated here.

## 1. Where the model stands (M7)

| part | state | evidence |
|---|---|---|
| Canonical GOS-Hand-1 (model 0.5.0, 20 finger DOFs + 2 wrist) | approved structure, LEGACY uncalibrated geometry, ROM undecided | R0 (synthetic correctness) |
| Long-finger flexion (MCP/PIP/DIP) | structure adequate for RGB-HJK included angles in observation space; DIP never observed there | R1 |
| MCP abduction / neutral splay | not separable from each other in any data used so far (M6, M7 splay feasibility); S0 kept | R1, negative result |
| Thumb hinge axes | effective (inclined, non-parallel) axes fit better than the legacy structure within participants; held-out-participant results in `docs/reports/m7-bham-population.md` | R1 (28 BHaM participants) |
| CMC flexion–axial coupling k | sign resolved after the M7 chirality audit; magnitude and sign depend on the assumed CMC structure | R1 |
| Opposition (contact-v1 r7) | purely geometric pass/fail; normal compatibility = diagnostic | R0 |

R2 (calibrated, quantitative) evidence does not exist yet for any joint.

## 2. Capabilities

| capability | what it needs kinematically | needs the full 20-DOF model? | lower-dimensional observable alternative | main risks / observability |
|---|---|---|---|---|
| **Independent finger movement** (per-finger flexion state) | per-finger flexion (MCP+PIP, DIP coupled) | No. A per-finger "curl" scalar (1 DOF × 5) or MCP + PIP (2 × 5) covers most uses | finger-curl features (e.g. fingertip-to-palm distance in the palm frame, summed flexion) | neighbour coupling (ring/little move together; M7 saw 7° middle-finger motion during an index-only task); DIP not observed by camera references |
| **Thumb opposition** (thumb meets a fingertip) | thumb CMC (2 DOF), MCP, IP, and the fingertip positions; contact geometry | Partly. Detection of "contact with finger n" can use distances; *how* (pad vs tip vs lateral) needs thumb orientation (axial rotation) | thumb-tip-to-fingertip distances (5 values), plus a coarse thumb-pad orientation when available | thumb axial rotation is not observed by a single camera; CMC coupling and hinge inclination are participant-specific (R1); the 4-DOF legacy thumb does not produce a natural pulp pinch (M1–M3) |
| **Finger spreading** | MCP abduction of all fingers | No for "spread vs closed" (1 global scalar or 4 inter-finger angles) | inter-fingertip / inter-PIP angles in the palm plane, relative to the user's own rest | absolute splay is a gauge (offset vs abduction); only CHANGES from a user's own rest are observable and should be used |
| **Discrete gesture recognition** (a vocabulary of poses/motions; I01–I02 activation and vocabulary topics) | a pose class per frame/sequence | No. Classifiers can work on observable features; the full model is useful to generate/label synthetic and real training data and to define gestures unambiguously | curl ×5, spread, opposition distances ×4, wrist flex/deviation, plus their velocities | must keep accidental activations low (the ≤ 1 unintended external action / 8 h figure is a separate requirement from sensing accuracy); gestures should avoid relying on unobservable quantities (thumb axial rotation, absolute splay) |
| **Continuous pointer / scroll** (continuous interaction topic) | 1–2 continuous, low-noise, monotonic control signals | No. A single well-observed DOF (e.g. thumb sliding along the index, index MCP flexion, wrist flexion) suffices | the chosen DOF's observable proxy, with per-user range calibration | drift and coupling (moving one finger moves the signal of another); needs smoothing and a clutch (hybrid activation, safe cancellation) |
| **Confidence- and observability-aware behaviour** (feedback, safety, personalisation topics) | per-joint uncertainty and an explicit "unobservable" state | Yes, as the reference: the 20-DOF model is where uncertainty and observability are defined (null = unobserved, status `estimated/unavailable/ambiguous`) | per-feature confidence; refuse or downgrade a gesture when its features are unobserved | never substitute missing data; propagate uncertainty to the gesture decision; deliberate authorisation for high-impact actions |

## 3. Architecture implication (proposed, not decided)

1. **Two layers.** (a) The canonical 20-DOF model as the *reference and labelling* layer: synthetic data, benchmark
   definitions (GOS-Bench-1), visualisation and the place where uncertainty/observability live. (b) A small set of
   *observable features* (curl ×5, spread, opposition distances, wrist ×2, ≈ 12–15 values) as the *interaction* layer that
   gestures and continuous controls are defined on. Features are computed from the model (or estimated directly) and always
   carry a confidence.
2. **Define gestures on features, validate on the model.** A gesture is specified by feature ranges and dynamics; the model
   is used to check that the specification is anatomically realisable and to generate test cases.
3. **Per-user calibration on observable quantities only**: rest posture (splay, curl offsets), ranges; never absolute
   splay or thumb axial rotation unless a calibrated reference has shown them to be observable.
4. **Which capabilities need what evidence before product use**: discrete gestures and spread/curl features can proceed on R1
   evidence for design; any quantitative accuracy claim (I/NF targets, GOS-Bench-1 thresholds) needs R2 reference data.

## 4. Open questions for the architect

- Which minimal feature set (and its definitions) should be standardised next to GOS-Bench-1?
- Should thumb opposition *type* (pulp/tip/lateral) be a product capability before thumb axial rotation is observable?
- Is a per-user calibration session (rest + range of each feature) acceptable for the personalisation requirement?
