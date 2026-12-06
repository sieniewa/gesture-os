# Product generations G0–G5 and their gates (M14)

**What this document is:**

- Generations describe **product capability**. Milestones (M0–M14) remain the engineering history and work units. Each
  milestone maps to one generation.
- **No dates are given.** Exit criteria are measurable; a generation is complete only when its criteria are met with
  evidence at the stated level.
- Today the project is **in G0, with G1 blocked at H0**.

## Overview

| gen | name | status | exit gate (summary) |
|---|---|---|---|
| G0 | Scientific foundation | **largely done** (M0–M13); M7 items open | software, models, evaluators and protocols in place and tested |
| G1 | Physical sensor demonstrator | **blocked at H0** (outreach DRAFT) | verified acquisition on real hardware: T1–T14 + timing on the exact configuration, raw evidence kept (H1); safety review for wear (H2) |
| G2 | Gesture controller | not started | E1a/E1b gates on people (A1, P2, U1 screening, A6, PS1) + receiver-side safe stop + reviewed E1b gate; Workflow A pilot shows value |
| G3 | Personal interface platform | not started | semantic vocabulary transfers across ≥ 2 apps (Workflow C); versioned interfaces S1/S2/P1; personalization survives re-donning |
| G4 | Multimodal wearable | not started | compact wearable; ring or alternative sensor justified by measured information gain (RD4); continuous control with demonstrated release (C0) |
| G5 | Personal motor interface | vision | rich motor tracking (RD3) validated at R2; typing / XR / assistant / robotics integrations with measured value |

## G0: Scientific foundation (M0–M13)

- **User-facing:** none. Hand Lab for research visualization.
- **Technical:**
  - GOS-Hand-1 and its evaluation tools (GOS-Bench-1);
  - dataset registry and adapters;
  - real-time core;
  - interaction state machine with C1;
  - gate evaluators;
  - statistics revision 5;
  - bench and timing tools.
- **Open scientific questions:**
  - thumb axes and coupling uncalibrated;
  - anatomical ROM undecided;
  - abduction-resolving reference data missing (M7);
  - all sEMG findings are offline replays of public data (R1 at best).
- **Dependencies:** none external.
- **Exit:** met for the software part. The M7 items (Phase-A capture, abduction-resolving data) stay open and do not block
  G1.
- **Upgrade compatibility:** GOS-Hand-1 canonical and unchanged; experimental models versioned.
- **Risks:** over-investment in simulation; mitigated by the M14 priority on hardware.
- **Cost drivers:** engineering time only.
- **Owner decisions:** approvals still pending in `docs/DECISIONS.md` (PROPOSED items).

## G1: Physical sensor demonstrator

- **User-facing:** none. A bench rig recording phantom signals, later (after H2) the developer's own forearm.
- **Technical:**
  - an acquisition configuration classified VERIFIED or failed at 12/16 ch × 1/2 kHz;
  - inter-chip timing per the sync verdict;
  - dropouts and drift measured;
  - raw data kept.
- **Open scientific questions:**
  - Is PiEEG-16 timing usable (shared clock? phase per restart?)
  - noise floor vs sEMG needs;
  - continuity under sustained load.
- **Dependencies:**
  - R2 answers;
  - borrowed or bought hardware;
  - logic analyser only after test-point access is confirmed;
  - a qualified reviewer for H2.
- **Exit criteria:**
  - H1: LA0 pass; T1–T14 pass on the exact configuration; timing steps 1–8 (or the per-restart criteria); scope label
    FULL_12CH/FULL_16CH.
  - H2: independent sign-off covering S12.1 isolation, REF/BIAS and current paths; pre-wear verification; owner
    body-contact authorization.
- **Upgrade compatibility:** `emg-session@2` storage and the analysis tools are reused; Q1 quality fields are added from the
  observed failures (ADR-001).
- **Major risks:**
  - PiEEG-16 timing or noise inadequate → fallback F3 (8-channel reduced scope) or F4 (borrowed research system);
  - no reviewer available;
  - the board has no isolation.
- **Cost drivers:**
  - PiEEG-16 listed at USD 450 (shield only);
  - Raspberry Pi and accessories;
  - analyser (example list price USD 499);
  - reviewer fee (unknown).
  - Planning ceiling USD 1,600 (not approved spending).
- **Owner decisions:**
  - send R1–R4;
  - cost review of verified quotes;
  - acquisition authorization;
  - reviewer engagement;
  - body-contact authorization.

## G2: Gesture controller

- **User-facing:** a few deliberate gestures controlling safe, bounded computer actions (C1). First external actions only
  after a reviewed E1b gate.
- **Technical:**
  - E1a then E1b shadow under a registered revision-5 plan;
  - one receiver with receiver-side stop measurement (A6);
  - DeviceCapability for that receiver;
  - persisted UserMotorProfile (P1).
- **Open scientific questions:**
  - intentionality in everyday movement (RD1);
  - re-donning (RD2);
  - whether a classical decoder suffices.
- **Dependencies:** G1 (H2 included); registered observation plan; participants under proper approval.
- **Exit criteria:**
  - A1 pooled lower bound ≥ 99 % (equal-thirds mixture);
  - P2 participant-aware lower bound ≥ 90 % with ≤ 60 s quick recalibration;
  - U1 screening ≤ 1 % (one-sided, cluster-aware) with intended-command success ≥ 95 %;
  - A6 strict census;
  - PS1 at the E1b level;
  - Workflow A pilot: preferred over the keyboard shortcut by a pre-registered criterion.
- **Upgrade compatibility:** the interaction layer is unchanged (layering test); decoders are swappable behind
  `WindowDecision`.
- **Major risks:**
  - false activations in daily life;
  - session-to-session drift;
  - fatigue;
  - no value over shortcuts.
- **Cost drivers:** participant time, a receiver build, reviewer time.
- **Owner decisions:**
  - registration of the observation plan;
  - E1b gate reviewer;
  - which workflow to pilot.

## G3: Personal interface platform

- **User-facing:** the same learned gestures drive several applications and devices; personal settings persist.
- **Technical:**
  - semantic operation layer (S1);
  - targets and permissions (S2);
  - versioned profiles with a compatibility key (P1);
  - first developer interface: a documented event stream, not a full SDK.
- **Open scientific questions:** cross-application transfer (RD5); vocabulary size vs reliability.
- **Dependencies:** G2.
- **Exit criteria:** Workflow C shows transfer to a second application without retraining, by a pre-registered relearning
  criterion; a profile survives re-donning within P2; interfaces versioned with migration tests.
- **Upgrade compatibility:** semantic operations are the stable contract for applications.
- **Major risks:** vocabulary too small to matter, or too large to stay reliable; platform lock-in by OS vendors.
- **Cost drivers:** integration engineering, user studies.
- **Owner decisions:**
  - the semantic vocabulary;
  - API stability policy;
  - developer-kit timing.

## G4: Multimodal wearable

- **User-facing:** a compact wristband (optional ring) with continuous control and faster calibration.
- **Technical:**
  - custom or partner hardware;
  - fusion with the `motor-state@1` record (M1);
  - continuous control (C0) only after release and false-stop performance are demonstrated.
- **Open scientific questions:**
  - information gain from a ring or alternative sensor (RD4);
  - motor bandwidth (RD3).
- **Dependencies:** G3; measured information gain; hardware partner or funding.
- **Exit criteria:**
  - the ring (or other sensor) shows a pre-registered accuracy or bandwidth gain at R2;
  - continuous control passes A6 and PS1;
  - comfort and battery against the NF requirements.
- **Upgrade compatibility:** layers 4–6 unchanged; layers 1–3 redesigned as needed.
- **Major risks:**
  - hardware cost and complexity;
  - regulatory classification;
  - comfort.
- **Cost drivers:** industrial design, electronics, certification, manufacturing.
- **Owner decisions:** build vs partner, regulatory strategy, funding.

## G5: Personal motor interface

- **User-facing:** expressive, high-bandwidth input (typing, creative, XR, assistants, robotics).
- **Technical:** rich hand-state estimation validated against calibrated references (GOS-Hand-1 at R2) and broad device
  interoperability.
- **Open scientific questions:**
  - Can wrist sensing recover enough finger information?
  - long-term personalization.
- **Dependencies:** G4; R2 reference datasets; partners.
- **Exit criteria:** to be defined from G4 evidence. It is a vision until then.
- **Major risks:** the science may not support the bandwidth; competition from large platforms.
- **Owner decisions:** whether to pursue at all, based on G3/G4 evidence.

## Milestone → generation map

| milestones | generation |
|---|---|
| M0–M7 (hand model, datasets, thumb, contact) | G0 (M7 items open) |
| M8–M13 (sensing feasibility, rig design, acquisition and timing tooling, interaction safety, statistics, outreach) | G0, preparing G1 |
| M14 (vision, ADR-001, outreach package, physical milestone definition) | G0 → G1 transition |
| next physical milestone (H0 → H1) | G1 |
