# E1 experimental protocols (M9) — staged

All stages:
- record with `gesture-os/emg-session@2` (M10; `@1` files remain readable);
- evaluate with `gesture_os/sensing/gates.py` against `research/m9/acceptance_gates.json`;
- report per participant, never pooled only.

The gesture vocabulary is **6–8 core gestures** (A3), chosen in E1a from candidates that are distinguishable from rest and
from each other. Candidates include:
- hand close;
- hand open;
- thumb–index pinch;
- thumb–middle pinch;
- index extension (point);
- wrist flexion;
- wrist extension;
- a dedicated activation gesture (e.g. a double pinch or a sustained hand-open, held ≥ 0.4 s).

## E1a — developer-only bench validation (no external actions)
Goal: safe, good-quality signals and a working acquisition chain.
1. **Safety gate:** sign-off per `safety-power.md` §6 before first wear. Laptop on battery.
2. **Signal quality** (gel condition, then dry):
   - rest noise RMS per channel;
   - 50/60 Hz ratio;
   - saturation;
   - electrode-skin settling over 10 min;
   - motion artefact during arm movement without finger activity.
3. **Recordings** (3 repetitions each, 5 s holds + 5 s rest, plus slow transitions):
   - rest;
   - isolated finger flexion/extension (each finger);
   - candidate gestures;
   - wrist postures (neutral, flexed, extended, pronated, supinated).
4. **Synchronisation:**
   - IMU vs EMG (shared clock or hardware pulse);
   - reference video via LED/tap events;
   - a ≥ 5 min clock-sync fit.
5. **Live viewer** (`tools/m9_live_view.py`) used during donning to check every channel.
6. **Montage comparison:** monopolar vs ring-CAR vs bipolar (H2), gel vs dry (H9).
7. **Exit criteria:**
   - no safety anomaly;
   - all 16 channels within quality limits for gel;
   - dry-condition quality documented;
   - sync residuals logged;
   - candidate vocabulary chosen with offline within-session accuracy reported.

## E1b — developer-only interaction prototype
Goal: the full interaction loop with non-destructive PC commands, plus latency, accidental actions and re-wear.
1. **Activation:** implement the deliberate activation gesture; measure detection over ≥ 368 attempts across sessions
   (A1 needs 368 zero-miss attempts to demonstrate ≥ 99 % at 95 % two-sided confidence).
2. **Decoder:** 6–8 gestures; compare decoders under one interface (`rt.pipeline.EmgDecoder`-compatible):
   - classical TD+LDA baseline;
   - shift-robust features or adaptive recalibration (audit finding 7);
   - sEMG-only vs sEMG + IMU features.
3. **Interaction:** activation → ARMED; discrete gestures → allow-listed non-destructive commands (e.g. next slide, media
   play/pause, scroll); clutch → continuous control; clutch release → safe stop.
   Dispatcher: `dry_run` first, then `enabled` with a keyboard stop key.
4. **Latency** (host monotonic clock):
   - A4 post-recognition action p95 ≤ 200 ms;
   - A5 feedback p95 ≤ 200 ms;
   - A6 safe stop ≤ 100 ms after detected clutch release;
   - also onset → recognition latency (reported, not gated).
5. **Re-wear:** ≥ 6 donnings on ≥ 3 days, with band rotation/offset logged. Recalibration procedure ≤ 60 s (P3). Report
   accuracy with and without recalibration (P1/P2), and **warn below 85 % (W1)**.
6. **Background activity:** continuous wear blocks with no intended gestures (typing, mouse use, walking, carrying objects,
   phone use, conversation gestures).
   - Count every external command; review against video.
   - Report events, monitored hours and the exact interval (A2).
   - Accumulate ≥ 29.5 event-free hours before claiming A2 is demonstrated (≤ 1 per 8 h at 95 %); 8 h without events
     demonstrates nothing.
7. **Exit criteria:** all approved gates pass at the point level for the developer, the provisional gates are reported, and a
   decision is taken on the vocabulary and decoder for E1c.

## E1c — multi-participant feasibility
Preconditions: consent form, privacy review and any applicable ethics requirements in place; safety sign-off covering
participant use.
- **Participants:** ≥ 10, each on 3 days (e.g. day 1 / day 2–4 / day 8–15), several donnings per day, with band repositioning
  (deliberate rotation ± 1 electrode pitch in one block).
- **Conditions:**
  - postures: seated, standing, arm raised, forearm pronated/supinated;
  - static holds;
  - gestures while walking;
  - background activity (typing, carrying, incidental hand movement, no-gesture periods);
  - explicit recalibration blocks (≤ 60 s).
- **Splits:**
  - held-out sessions (train days 1–2 → test day 3);
  - held-out participants (leave-one-participant-out);
  - recalibration conditions (none / ≤ 60 s / longer, reported separately).
- **Metrics:** all gates per participant with exact intervals; accidental actions with actual monitored hours per
  participant; confusion matrices; rest/no-gesture false-detection rates; latency distributions.
- **Stop/hold rules:** any safety event → stop; W1 triggered for ≥ 2 participants → investigate (electrode fit, vocabulary,
  decoder) before continuing.

## What E1 does NOT claim
- continuous 20-DOF pose tracking;
- dry-band performance from GRABMyo numbers;
- long-term safety from short monitored periods;
- generalisation beyond the participants and conditions tested.
