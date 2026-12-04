# M10 revised interaction safeguards against false activations

Code: `python/gesture_os/rt/safeguards.py`, `python/gesture_os/rt/interaction.py` (new options; defaults reproduce M9),
`python/gesture_os/rt/actions.py` (shadow counting, E1b gate). Replay: `python/tools/m10_interaction_replay.py` →
`docs/reports/m10-interaction-replay.md`, `web/samples/m10_interaction_replay.json`, frozen selection
`web/samples/m10_interaction_selection.json`. Tests: `test_m10_safeguards.py`, `test_m10_interaction_replay.py`.

**The ActionDispatcher stays disabled.**

- `ActionDispatcher(mode="enabled")` now raises `PermissionError` unless a human-signed, reviewed E1b gate record
  (`gesture-os/e1b-gate@1`, checks E1B-1…E1B-6) covers the frozen `interaction_config_id`.
- No such record exists. The test fixture is labelled as a fixture.
- In `disabled` / `dry_run`, every command that would have executed is counted as a **shadow action**, separately from
  executed external actions.

## Safeguards

| layer | safeguard | parameters (chosen on development data only) |
|---|---|---|
| window | posterior rejection: top-1 posterior ≥ `min_posterior` | 0 / 0.8 / 0.9 / 0.95 / 0.98 |
| window | margin rejection: top-1 − top-2 ≥ `min_margin` | 0 / 0.6 |
| window | open-set rejection: nearest-class Mahalanobis distance (training standardisation, shrunk pooled covariance) ≤ q-quantile of the **training** windows' distances | off / q = 0.99 / 0.95 / 0.90 |
| window | IMU motion gate: reject while gyro magnitude or \|accel\| − g exceeds a threshold, plus a hold time | interface + synthetic test only; thresholds are placeholders (GRABMyo has no IMU) |
| interaction | rejected windows (`reject`) count as rest and as a clutch miss while ENGAGED (a rejection stops continuous control) | always on |
| interaction | quiet-before-activation: an activation hold counts only if it directly follows ≥ `activation_requires_quiet_s` of rest/reject | 0 / 0.5 s |
| interaction | one-shot / auto-disarm: back to DISARMED after N discrete actions (N = 1: one deliberate activation per command) | off / on |
| interaction | confirmation windows for discrete gestures (M9) | 3 / 5 |
| action | E1b gate on `enabled`; non-destructive allow-list (M9); shadow counting | always on |

## Replay (software verification on spliced GRABMyo data; NOT E1 evidence)

- **Design.** Per participant, a day-8 decoder and open-set model were trained on runs 1–3. Runs 4–7 were replayed as command
  episodes (activation slice → gesture), mixed with five **non-vocabulary movements never seen in training**: thumb
  adduction, thumb + index extension, index + middle extension, forearm supination, forearm pronation.
- **Selection.** 320 configurations were evaluated on development participants 1–10. The selection rule was declared in the
  tool before any evaluation. The selection was frozen before the held-out participants 11–20 were processed.
- **Selected configuration:** posterior ≥ 0.9, 5 confirmation windows, one-shot.

Held-out participants 11–20 (≈ 1.19 h replayed; 240 command episodes):

| configuration | episodes succeeded | unintended commands / replayed h | during non-vocabulary movements / h | unintended activations / h |
|---|---:|---:|---:|---:|
| naive (M9 interaction) | 86 % | 644 | 294 | 18.5 |
| **selected on development** | **82 %** | **105** | **35** | 37.1 |
| posterior 0.9 only | 83 % | 622 | 303 | 17.7 |
| open-set q 0.95 only | 45 % | 311 | 91 | 5.9 |
| quiet 0.5 s + one-shot only | 29 % | 45 | 9 | 6.7 |

### Findings

1. **The naive M9 layer is confirmed unusable.** It produced 644 unintended command opportunities per replayed hour on held-out
   participants, consistent with M9's 380–780 /h.
2. **The development-selected safeguards cut unintended commands about 6× (644 → 105 /h) while keeping 82 % of episodes.** The
   largest single contributor is one-shot plus longer confirmation. Posterior rejection alone barely helps: wrong decisions
   are confident.
3. **Unintended activations doubled with one-shot (18.5 → 37 /h).** The system spends more time DISARMED, so misclassified
   `hand_open` windows arm it more often. Activation itself needs a stronger safeguard:
   - quiet-before-activation reduced unintended activations to 6.7 /h, but at a large cost in success with this decoder;
   - so did a dedicated activation gesture or sequence (E1 question).
4. **Open-set rejection calibrated on training windows rejects 64 % of later windows on the same day** (feature drift between
   runs), which hurts success badly. It needs calibration on held-out calibration windows or adaptive thresholds before it is
   useful.
5. **Every configuration remains 2–3 orders of magnitude above the A2 rate** (0.125 /h). This holds even on spliced static data
   without daily activity. sEMG gesture control needs much stronger rejection before external actions can be considered.
   E1b must start in shadow mode with registered observation periods (`e1-statistical-evaluation.md`).

## Limits

- Spliced 5 s static holds, wet electrodes, seated. Rest EMG is reused within a run. No transitions, no daily background
  activity, no IMU.
- Non-vocabulary movements are deliberate GRABMyo gestures, not daily activities.
- Rates are per replayed hour of spliced data, not per hour of wear. 10 + 10 participants.

## E1 follow-up experiments (PROPOSED; developer-only, shadow mode)

- **IS1:** background-activity recording with the dispatcher disabled (typing, mouse, phone, walking, eating), registered
  periods, shadow A2 estimate.
- **IS2:** activation-gesture candidates (hold, double gesture, gesture + IMU tap), measured on activation attempts (A1
  strata) and on unintended activations.
- **IS3:** open-set thresholds calibrated on the calibration donning and evaluated on the next donning (RC6).
- **IS4:** IMU motion-gate thresholds from E1 IMU data.
