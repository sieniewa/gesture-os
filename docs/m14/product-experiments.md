# Product discovery: semantic operations and workflow experiments A–C (M14, specifications only)

**Status:**

- Lightweight experiment SPECIFICATIONS.
- No participant has been recruited, nothing has been tested, and no result exists.
- Sensor-based versions need G2 (H2, registered plan, reviewed E1b gate for any external action).
- A sensor-free pilot (§4) can test value earlier, but still needs owner approval and informed consent for anyone other than
  the developer.

**Objective:** find where Gesture OS adds enough value that someone would **prefer** it to their current input.

## 1. Semantic operations (candidate vocabulary)

| operation | meaning | example bindings (not final) | C1 bound |
|---|---|---|---|
| Activate | deliberate start of an interaction | activation gesture (`hand_open` hold in the current config) | – |
| Select | choose the focused item | click or enter at the focus | 1 action |
| Navigate | move focus or position | next/previous slide or page, scroll | ≤ 5 lines, 1 slide |
| Adjust | change a value | volume, brush size, zoom step | 1 step |
| Confirm | accept a pending action | release confirmation (C1) or confirm gesture | – |
| Cancel | abort a pending action and disarm | cancel gesture or operator cancel | – |

The gesture → operation mapping is **not finalized**. Gaps S1/S2 (ADR-001) are implemented only after experiments choose
the vocabulary.

## 2. Common method

- **Design:** within-subject. Gesture condition vs the best conventional alternative (keyboard shortcut, mouse, existing
  controller). Counterbalanced order. Practice block before measured blocks.
- **Pre-registration:** hypotheses, primary metric, sample size, stopping and exclusion rules, before any data. The same
  discipline as the E1 plans.
- **Primary metrics** (defined per workflow below), with all secondary metrics reported:

| metric | definition |
|---|---|
| task completion time | median per condition, per participant, with a CI |
| error rate | wrong or missed operations per 100 intended |
| false activations | unintended operations per hour of task time, plus during a registered non-task period |
| learning time | trials to reach a stable criterion (e.g. 3 consecutive error-free blocks) |
| calibration time | wall-clock time of the calibration procedure (≤ 60 s quick target) |
| effort and fatigue | NASA-TLX (raw) per condition; Borg CR10 for arm/hand after each block |
| preference | forced choice + 7-point strength, and "would you keep using it for this task?" |
| transfer | (C only) trials to criterion in app 2 after learning in app 1, vs learning app 2 fresh |

- **Safety:** sensor conditions run C1 (one bounded action per activation, default-deny) with the dispatcher in `dry_run`
  until a reviewed E1b gate exists. Sensor-free pilots use no wearable electronics.
- **Sample size:** set per hypothesis. As a planning anchor, a paired comparison with a medium effect (d = 0.5, α = 0.05,
  power 0.8) needs about 34 participants. Early pilots (5–8 people) are for feasibility and effect-size estimation only and
  never claim superiority.

## 3. Workflows

### A: computer productivity (V1 candidate)

- **Task:** writing or reading with interleaved auxiliary actions: next/previous page, scroll a few lines, dismiss a
  notification, accept/reject a suggestion.
- **Comparison:** keyboard shortcuts (and the mouse where users prefer it).
- **Primary metric:** interruption cost, i.e. the time lost on the primary task around each auxiliary action. The
  hypothesis is that gesture input loses less because the hands stay on the keyboard.
- **Value condition:** gesture is preferred, or interruption cost is lower, with false activations ≤ the registered
  tolerance.
- **Kill condition:** no preference and no time benefit after learning. Then V1 needs a different use case.

### B: creative applications

- **Task:** drawing, photo or video editing with auxiliary adjustments: brush size, zoom, undo, timeline step.
- **Comparison:** keyboard modifiers or a dedicated controller (e.g. a dial or pad), if the user owns one.
- **Primary metric:** adjustment time and number of tool/hand switches per minute.
- **Note:** continuous adjustment needs C0 or C2, which are not enabled. Use bounded steps (C1) until release performance
  is demonstrated.

### C: cross-application interaction (RD5)

- **Task:** learn the semantic vocabulary in app 1 (e.g. slides), then use it in app 2 (e.g. document reader or media
  player) with the same operations.
- **Comparison:** learning app 2 with an unrelated mapping, or app-specific shortcuts.
- **Primary metric:** transfer (trials to criterion in app 2) and errors in the first app-2 block.
- **Value condition:** transfer is better than the control by the pre-registered margin.

## 4. Sensor-free pilot (can start before hardware)

- **Purpose:** test whether the V1 actions are worth automating at all, before G2 exists.
- **Method (Wizard-of-Oz):**
  - the participant makes the gesture;
  - an experimenter (or a foot pedal or keyboard as a stand-in) triggers the same bounded action;
  - a scripted 5 % false-trigger rate and 300 ms latency simulate realistic imperfection.
- **What it measures:**
  - preference;
  - interruption cost;
  - tolerance to false triggers and latency.
- **What it does not measure:** sensing accuracy. Results are labelled "simulated recognition" and never presented as
  Gesture OS performance.
- **Cost:** a laptop and a script. The developer can self-pilot immediately; others need consent and owner approval.

## 5. Decision use

| result | decision |
|---|---|
| A shows clear value in sensor-free and later sensor pilots | V1 = Workflow A; G2 effort focused there |
| A fails, B or C show value | re-target V1 |
| no workflow shows preference | stop product engineering beyond research kits; revisit positioning (`business-strategy.md`) |
