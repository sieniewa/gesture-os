# Gesture OS: product vision (M14, concise)

**Status:** strategic direction from the owner's M14 directive, written down by engineering. It is a direction, not a
claim. **What has been demonstrated today:** software, models, evaluation tools and replay studies on public datasets. No
physical sensor measurement, no human sEMG recording and no product capability exists yet (`docs/m13/go-no-go.md`, `physical-milestone.md`).

## What Gesture OS is becoming

A **personal motor-input platform**: deliberate human movement, sensed at the wrist (later wrist + ring), becomes reliable
input for computers, phones and other devices.

- **One interaction language** (activate, select, navigate, adjust, confirm, cancel) works across applications and devices.
- **Sensing, models and devices can improve** without rebuilding the interaction layer above them.

The goal is not to replace every keyboard or mouse. It is a portable input modality that complements or replaces
conventional input **where that gives measurable value**: fewer interruptions, hands-busy or away-from-desk control, XR and
assistant interaction, accessibility.

## Intended evolution (each step must earn the next)

1. Reliable wrist-based recognition of a few deliberate gestures (G1–G2).
2. Safe, intentional control of computers and phones with a small semantic vocabulary (G2–G3).
3. Continuous and expressive finger interaction (G4).
4. Optional ring or additional sensors where they measurably add information (G4).
5. High-bandwidth motor input: typing, creative tools, XR, AI assistants, robotics (G5).
6. A developer ecosystem on stable, versioned interfaces (G3 onward).

## Principles

- **Upgrade, don't rebuild.** New sensors and models plug in below stable interfaces (`adr-001-platform-interfaces.md`).
  Physical parts (electrodes, front-ends, housings) and trained models are expected to need redesign or retraining, and
  that is planned for, not hidden.
- **Intent before capability.** A gesture that fires when the user did not mean it is worse than no gesture.
  - Default-deny, deliberate activation, bounded actions (C1) and safe cancellation come before bandwidth.
  - The governing requirement is ≤ 1 unintended external action per 8 h.
- **Evidence levels are explicit.** R0 synthetic, R1 real video or estimators, R2 calibrated measurements. Simulated
  results never stand in for physical ones.
- **Value before technology.** Every feature ties to a user benefit, a research question (`research-program.md`) or a
  necessary infrastructure capability.
- **Safety and data discipline.** No body contact without an independent safety decision. Non-commercial data never feeds
  product assets. Recordings stay outside the repository.

## The smallest genuinely useful V1 experience (hypothesis, to be tested)

> **A wrist controller that performs a handful of safe, bounded computer actions on deliberate command, without leaving
> the keyboard or the current task.**

Example: during writing or reading, next/previous page, scroll a few lines, and dismiss a notification. Each action needs
a deliberate activation, is bounded (C1), and can be cancelled.

V1 is useful only if it beats the keyboard shortcut it replaces on at least one of:

- interruption cost;
- reach (hands away from the keyboard);
- comfort;

with no more false activations than the user tolerates. Workflow A in `product-experiments.md` tests this.

**V1 needs:**

- verified acquisition hardware (G1);
- intentional recognition passing the E1 gates in the user's real setting (G2);
- one receiver with receiver-side safe stop and an E1b gate.

None of these exists yet.

## Immediate priority

Move from software preparation to **hardware evidence**:

- owner sends R1–R4 (`outreach.md`);
- R2 answers decide the bench path;
- a separate acquisition authorization;
- then the H1 phantom bench on real equipment (`physical-milestone.md`).
