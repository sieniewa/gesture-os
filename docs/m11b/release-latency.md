# M11b safe release: latency decomposition, fast release detection, findings

Status: **research finding (R2-signal replay, shadow mode)**. Architect directive M11b §5. Executed external actions: 0.
Code: `python/gesture_os/rt/release.py` (`EnvelopeReleaseDetector`, `StreamingEnvelope`, `RELEASE_EVENTS`),
`InteractionManager.external_release` (`python/gesture_os/rt/interaction.py`). Study: `python tools/m11b_release_latency.py`
→ `docs/reports/m11b-release-latency.md`, `web/samples/m11b_release_latency.json`. The detector configuration was frozen on
development participants 1–10 (`web/samples/m11b_release_selection.json`) before held-out participants 11–20 were run.

## 1. Bottom line

- **A6 (≤ 100 ms from detected release to receiver-confirmed stop) is NOT DEMONSTRATED.** Software decision → dispatcher
  hand-off (events 4 → 5) takes microseconds. Receiver-confirmed stop (event 6) cannot be measured in shadow mode, so 5 → 6
  is unknown. It needs a receiver with its own timestamped acknowledgement and a reviewed E1b external-action gate.
- **The 240 ms maximum is explained, and it is not computation.** Physical release → STOP on the M11 classifier path =
  hop phase (0–50 ms, median ≈ 25 ms) + 1–4 more 50 ms windows. A 200 ms window still contains clutch EMG after the hand
  opens, and the label only flips once roughly 76–83 % of the window is post-release. Feature extraction + LDA take
  0.11 ms median per window. Dispatch takes µs.
- **That path fails a 100 ms budget.** Held-out, same day: 79 % of releases exceed 100 ms (median 152, p95 222, max 242 ms).
- **Proposed correction: a fast envelope release detector OR-ed with the classifier.** It can only STOP, never start.
  Held-out, same day: median 72 ms, but p95 183 ms and 25 % > 100 ms, because 3 of 10 held-out participants had no usable
  threshold (the detector is disabled and the classifier path remains). In the 7 separable sessions: median 69, p95 86,
  max 138 ms, 4 % > 100 ms.
- **The bigger problem is premature stops, not latency.** On the classifier path the held clutch flickers out
  20–47 times per engaged minute (held-out same day 28.7/min). Each flicker is a STOP during an intended hold. That is safe
  in direction but makes continuous control unusable. The fast detector does not fix this; post-hoc smoothing reduces it
  only partly (15–20/min).
- **Verdict: continuous external interaction stays NO-GO.** Offline GRABMyo results cannot change that (stop condition).

## 2. The six events

| # | event | replay (this study) | real system | status |
|---|---|---|---|---|
| 1 | physical release | end of the spliced hand_close segment: exact but instantaneous (optimistic) | independent reference on its own clock: force/contact sensor on a separate battery logger with sync pulses, or ≥ 120 fps video; subject to the safety review | replay only |
| 2 | first detectable indication | 25 ms causal envelope below the session threshold: median 28 ms, p95 42 ms after event 1 (held-out) | same analysis on recorded raw EMG | replay only |
| 3 | software release detection | classifier: end of the first non-clutch window; detector: its evaluation time | pipeline decision log | measured |
| 4 | release decision | STOP emitted by `InteractionManager` (same call as 3) | `Command.t_decided_host_ns` | measured |
| 5 | receiver stop command | dispatcher hand-off in disabled mode: median 2 µs, max 32 µs (held-out) | dispatcher log + transport timestamps | host side only |
| 6 | receiver-confirmed stop | – | receiver acknowledgement with its own timestamp | **not measurable in shadow mode** |

The approved target runs from 3/4 to 6. Events 1 → 3 are outside that target. They are reported because they determine
how long control continues after the user lets go.

## 3. Held-out results (participants 11–20; frozen detector env = 25 ms, 5 × 10 ms evaluations, 5th/95th percentile)

| condition | system | release → STOP median / p95 / max ms | > 100 ms | premature stops / engaged min |
|---|---|---|---:|---:|
| same day | classifier only (M11) | 152 / 222 / 242 | 79 % | 28.7 |
| same day | classifier OR detector | 72 / 183 / 223 | 25 % | 28.7 |
| same day | – separable sessions only (7 participants) | 69 / 86 / 138 | 4 % | – |
| re-donned, stale calibration | classifier OR detector | 67 / 165 / 223 | 35 % | 37.6 |
| re-donned, k = 1 recalibration | classifier OR detector | 69 / 140 / 175 | 11 % | 46.9 |

Post-hoc systems were designed after these held-out results had been seen, so they are exploratory only. Requiring 2 or
3 consecutive non-clutch windows on the classifier path cuts premature stops to 19.6 and 15.1 per minute (same day). It
also adds 50–100 ms of latency (p95 272 and 321 ms). Keeping the detector as the fast path with 3-window classifier
release gives 72 / 179 / 223 ms at 19.6/min.

## 4. Proposed correction (PROPOSED; to be verified physically before any continuous external interaction)

1. **STOP = classifier release OR fast envelope detector.** The detector is calibrated per session from the clutch-hold and
   rest prompts the calibration already records (no extra time). `external_release` stops immediately. Afterwards the
   clutch can only re-engage after a quiet window, so a flicker in the classifier cannot restart control.
2. **Continuous control is permitted only in a session whose detector calibration is separable** (clutch 5th percentile
   above rest 95th percentile at the 25 ms envelope). Otherwise the session is limited to discrete commands. Held-out:
   3/10 sessions failed same day, 2/10 after re-donning with k = 1.
3. **The premature-stop rate needs its own acceptance limit before continuous control is reconsidered.** No limit is
   approved. Candidates to study: a dedicated clutch-hold model, hysteresis on the classifier side only (STOP still fast),
   and a better clutch gesture.
4. **E1b verification**, after the safety review and owner authorisation, with a physical release reference (event 1)
   and a receiver acknowledgement (event 6). Neither exists today.

## 5. Caveats

- **Splices are optimistic.** GRABMyo has no real releases: the clutch EMG stops instantaneously at a splice boundary.
  A real release decays over tens of ms and may add movement artefacts. That makes real detector latencies longer and
  can cause false stops this replay cannot see.
- **The premature-stop count belongs to the classifier and the clutch gesture (hand_close) on GRABMyo electrodes.** It is
  not a property of the detector. The denominator is intended-hold time from the first engagement in each hold to the
  release. It includes time spent disengaged after a premature stop; the onset of each hold before engagement is not
  counted.
- **Small groups.** 10 held-out participants, 3 holds × 4 runs each. These are single-participant shares, not population
  estimates. No confidence bounds are claimed.
- The processing time is from a cloud-container CPU, not a Raspberry Pi.

## 6. Questions for the architect

1. Should there be a target for physical release → software detection (1 → 3)? Proposal: p95 ≤ 100 ms in separable
   sessions, PROPOSED, and measured only in E1b with a physical reference. A6 alone does not cover the time the user has
   let go but control continues.
2. Approve the separability rule (continuous control only in separable sessions) as a session gate?
3. What premature-stop limit (per engaged minute) should continuous control meet before E1b?
