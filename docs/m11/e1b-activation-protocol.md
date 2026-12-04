# E1b activation-strategy protocol: continuous recordings, shadow mode (M11)

**Status: PROPOSED. BLOCKED until body contact is authorized.** Wearing any recording electrodes needs:
- `safety_gate.wear_permitted` (an independent human-signed review, including the M11 addendum S11.1–S11.6);
- a separate owner authorization (`docs/m11/safety-review-pathway.md`).

Nothing here authorizes body contact. External commands stay disabled throughout. The dispatcher runs `disabled` or `dry_run`.
`enabled` needs a reviewed E1b gate record (`safeguards.e1b_permitted`) and is outside this protocol.

**Why this protocol exists.**
- M10 showed that the selected configuration is not interaction-safe.
- The M11 replay (`docs/reports/m11-activation-study.md`) compares the four activation strategies on spliced GRABMyo holds.
  It can rank the logic, but it cannot set thresholds: spliced static holds contain no daily activity, real transitions,
  feedback or IMU.
- The directive: *"Do not choose thresholds based solely on spliced GRABMyo replay. Real continuous recordings are necessary."*

## Strategies under test (`python/gesture_os/rt/activation.py`)

| id | activation | cancel / release | starting parameters |
|---|---|---|---|
| A | activation gesture held → "pending" feedback → sustained confirmation → **release to rest** | releasing before "pending" cancels silently. A posture held past the release window, a broken confirmation or another gesture cancels and locks out until rest | frozen replay selection (`web/samples/m11_activation_selection.json`) |
| B | two-stage: gesture 1 held → rest gap → gesture 2 held, within a window (B-double: the same gesture twice; B-close: open then close) | omitting stage 2 or exceeding the window cancels | frozen replay selection |
| C | activation gesture held **and** an IMU confirmation movement (e.g. a deliberate wrist flick) within ± W | no IMU confirmation = no activation | replay EMG part; IMU detector and W set from E1b data |
| D | control: the existing hold-to-arm rule (M10 frozen configuration) | releasing before the hold time | M10 frozen |

Everything after arming is identical for all strategies:
- M10 frozen safeguards;
- one-shot commands;
- clutch-gated continuous control;
- safe stop.

The M11 rejection rules (`docs/reports/m11-rejection-study.md`) may be added to all strategies alike; they must not be added
to one strategy only.

## Recording (per session)

- **Format:** `emg-session@2` with the M10 recorder: raw codes, per-sample sequence numbers, host receive times,
  `contact="body"` (needs the wear gate), the layout and placement record.
- **IMU:** synchronized (required for C, and to label arm movement).
- **Video:** scene video for adjudicating intent; no face if avoidable.
- **Markers:** cue markers for every prompted attempt.
- **Storage:** recordings never enter the repository.
- **Shadow outputs:** every strategy runs in shadow on the live stream. Its decisions, feedback events (`pending`,
  `confirmed`, `stage1`, `candidate`, `cancelled:<why>`, `armed`) and shadow commands are logged with device and host times.
- **Feedback:** only the strategy being practised in a block gives feedback to the participant. Feedback changes behaviour
  (A is released on feedback), so attempts are attributed to the strategy that gave feedback.
- **Offline replay:** each strategy's unintended-activation exposure comes from replaying ALL strategies offline on the same
  recorded monitoring periods. The background hours are therefore shared and the comparison is paired.

## Session structure

| block | content | purpose |
|---|---|---|
| S0 | donning, placement photo, layout record, impedance/quality check | re-donning record |
| S1 | quick calibration (k = 1: one prompt per class incl. rest), timed from the first prompt to model ready; optional extended calibration, labelled | P2/P3 inputs; calibration-quality estimate before enabling interaction (M11 §5) |
| S2 | activation blocks, one per strategy, counterbalanced order: cued attempts in 4 postures (seated forearm on desk, arm hanging, arm raised, forearm pronated/supinated) | intended activation success, latency, failure under arm posture |
| S3 | abort blocks: cue "start and abandon" (A: release before feedback; B: stage 1 only; C: no confirmation movement; D: release early) | cancel success |
| S4 | command episodes: activation → command; clutch episodes with timed release | command success, release (decision → stop), missing stops |
| S5 | registered monitoring periods without intended gestures: typing and mouse, phone use, conversation gestures, carrying and handling objects, walking, reaching and forearm rotation, rest seated | unintended activations / commands per DISARMED hour, per activity category; false IMU events per hour (C) |
| S6 | doff, rest, re-don (between sessions; ≥ 6 donnings on ≥ 3 days, as in M9) | re-donning condition |

## Development vs test sessions (frozen thresholds)

1. **Development sessions** (first ≥ 2 days) set, per strategy:
   - hold, confirmation and window parameters;
   - the IMU detector and W for C;
   - the rejection thresholds.

   They also run the pre-registered strategy choice below.
2. **Freeze.** Before any test session, everything is frozen under one `interaction_config_id` and the plan is registered
   (`gesture-os/e1-observation-plan@1`).
3. **Test sessions** (later days, after re-donning) evaluate only the frozen configurations. A test result never changes a
   parameter. A new configuration needs a new plan and new test sessions.

## Pre-registered strategy choice (applied to development sessions)

1. **Eligibility:** among strategies whose intended-activation success has a lower two-sided 95 % exact bound ≥ 0.80 in
   every posture stratum, choose the one with the fewest unintended activations per DISARMED hour in the pooled monitoring
   periods.
2. **Ties:** shorter onset → command latency, then fewer movements per activation.
3. **Control:** D is always reported.
4. **No strategy eligible:** the outcome is "no strategy eligible" and is reported as such. No threshold is relaxed silently.

## Measures and statistics (two-sided 95 %, APPROVED)

| measure | definition | statistics |
|---|---|---|
| intended activation success | armed within the cue window, from DISARMED | exact binomial per posture stratum and pooled. A pooled pass must not hide a failing stratum (consistency rule: every stratum's lower bound ≥ the eligibility bound) |
| unintended activations | DISARMED → ARMED outside cue windows, per activity category | Poisson. The primary denominator is DISARMED hours in valid, complete, pre-registered periods. Incomplete periods are reported separately, with a partial-exposure sensitivity. All events are counted wherever they occur. No independence or stationarity is inferred |
| unintended commands (shadow) | shadow commands outside cue windows | as above; actual vs shadow kept separate (actual = 0 by construction here) |
| latency | onset → ARMED; onset → command | full distributions, median/p95, outliers listed |
| release | clutch release → STOP decision (decision time); receiver-side A6 needs the E1b-enabled stage | full distribution; missing stops and deadline exceedances listed individually |
| cancel | abort attempts that armed | exact binomial |
| effort | designed and measured contraction time, movements per activation, a 1–7 effort rating per strategy and session | descriptive |
| C only | IMU confirmation detection probability (S2); false IMU events per hour by category (S5) | exact binomial / Poisson. These replace the ASSUMED values of the M11 replay |

## What the M11 replay contributes and what it does not

- **Contributes:** working state machines with feedback events; starting parameters; evidence that the stricter strategies
  (A, B, C) remove most spliced-replay activations from incidental and prolonged openings, at a cost in intended success.
  The exact numbers are in the report.
- **Does not contribute:** thresholds, real accidental-activation rates, behaviour during daily activity, IMU false-event
  rates, the effect of feedback, transitions between real movements, or dry-electrode signals.
